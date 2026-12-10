from __future__ import annotations

import argparse
import collections
import email.utils
import http.client
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# Nemotron 3 Ultra 550B A55B (NVIDIA API Catalog / build.nvidia.com, OpenAI-compatible endpoint)
DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
API_KEY_ENV = "NVIDIA_API_KEY"

# Hard rate limit: never exceed 20 requests per minute (retries included).
MAX_REQUESTS_PER_MINUTE = 20
RATE_WINDOW_SECONDS = 60.0
MIN_ALLOWED_INTERVAL = RATE_WINDOW_SECONDS / MAX_REQUESTS_PER_MINUTE  # 3.0 s
# Extra spacing to absorb network latency jitter / timer resolution so the server
# never observes more than 20 requests in any 60 s window.
RATE_SAFETY_MARGIN = 0.25
DEFAULT_MIN_INTERVAL = MIN_ALLOWED_INTERVAL

DEFAULT_MAX_RETRIES = 4
DEFAULT_MAX_TOKENS = 16384
DEFAULT_TIMEOUT = 300.0
MAX_RETRY_DELAY = 120.0
RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}

MODEL_FAMILY_PATTERN = re.compile(r"nemotron-3-ultra", re.IGNORECASE)
THINK_PATTERN = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)
DIRECTIVE_PATTERN = re.compile(
	r"(?m)^\s*(?://|#|--|/\*+|\*+)?\s*@foez-bhai\b(?P<instruction>.*)$"
)


class NvidiaApiError(RuntimeError):
	def __init__(self, message: str, status: int | None = None) -> None:
		super().__init__(message)
		self.status = status


def log(message: str) -> None:
	print(message, file=sys.stderr, flush=True)


def truncate(text: str, limit: int = 2000) -> str:
	text = text.strip()
	return text if len(text) <= limit else text[:limit] + "... [truncated]"


class RateLimiter:
	"""Sliding-window limiter: at most `max_requests` per `window` seconds,
	and at least `min_interval` seconds between consecutive requests."""

	def __init__(self, max_requests: int, window: float, min_interval: float) -> None:
		self.max_requests = max_requests
		self.window = window + RATE_SAFETY_MARGIN
		# Never allow an interval shorter than the one implied by the RPM cap.
		self.min_interval = max(min_interval, window / max_requests) + RATE_SAFETY_MARGIN
		self._timestamps: collections.deque[float] = collections.deque()

	@property
	def last_request(self) -> float | None:
		return self._timestamps[-1] if self._timestamps else None

	def wait(self) -> None:
		while True:
			now = time.monotonic()
			while self._timestamps and now - self._timestamps[0] >= self.window:
				self._timestamps.popleft()

			delay = 0.0
			if self._timestamps:
				delay = self.min_interval - (now - self._timestamps[-1])
			if len(self._timestamps) >= self.max_requests:
				delay = max(delay, self.window - (now - self._timestamps[0]))

			if delay <= 0:
				self._timestamps.append(now)
				return
			time.sleep(delay)

	def cooldown(self) -> None:
		"""Sleep until another request would be allowed. Used at process exit so that
		back-to-back invocations of this script (e.g. in a CI loop) also respect the cap."""
		last = self.last_request
		if last is None:
			return
		remaining = self.min_interval - (time.monotonic() - last)
		if remaining > 0:
			time.sleep(remaining)


def parse_error_message(details: str) -> str:
	try:
		data = json.loads(details)
	except (json.JSONDecodeError, ValueError):
		return truncate(details) or "<empty body>"

	if isinstance(data, dict):
		error = data.get("error")
		if isinstance(error, dict) and error.get("message"):
			return str(error["message"])
		if isinstance(error, str) and error:
			return error
		for key in ("detail", "message", "title"):
			if data.get(key):
				return str(data[key])
	return truncate(details)


def describe_http_error(status: int, details: str) -> str:
	hints = {
		400: "Bad request (check the payload / max_tokens / prompt size).",
		401: f"Unauthorized: {API_KEY_ENV} is missing, invalid, or expired.",
		402: "Payment required: the NVIDIA account has run out of credits.",
		403: f"Forbidden: the {API_KEY_ENV} key does not have access to this model.",
		404: "Not found: the model ID or endpoint does not exist.",
		413: "Payload too large: the input file is too big for a single request.",
		422: "Unprocessable request: the API rejected the request parameters.",
		429: "Rate limited by the NVIDIA API.",
		500: "NVIDIA API internal server error.",
		502: "Bad gateway from the NVIDIA API.",
		503: "NVIDIA API / model is temporarily unavailable.",
		504: "NVIDIA API gateway timeout.",
	}
	hint = hints.get(status, "Unexpected HTTP error.")
	return f"NVIDIA API request failed: HTTP {status}: {hint} Details: {parse_error_message(details)}"


def retry_delay(headers, attempt: int) -> float:
	retry_after = headers.get("Retry-After") if headers else None
	if retry_after:
		try:
			return min(max(float(retry_after), 0.0), MAX_RETRY_DELAY)
		except ValueError:
			try:
				retry_at = email.utils.parsedate_to_datetime(retry_after).timestamp()
				return min(max(retry_at - time.time(), 0.0), MAX_RETRY_DELAY)
			except (TypeError, ValueError, OverflowError):
				pass
	return min(2.0 * (2 ** attempt) + random.uniform(0.0, 1.0), MAX_RETRY_DELAY)


class NvidiaClient:
	def __init__(
		self,
		api_key: str,
		model: str,
		base_url: str,
		limiter: RateLimiter,
		max_retries: int,
		timeout: float,
	) -> None:
		self.api_key = api_key
		self.model = model
		self.base_url = base_url.rstrip("/")
		self.limiter = limiter
		self.max_retries = max_retries
		self.timeout = timeout
		self.requests_made = 0

	def request_json(self, method: str, path: str, payload: dict | None = None) -> dict:
		url = f"{self.base_url}{path}"
		data = json.dumps(payload).encode("utf-8") if payload is not None else None
		headers = {
			"Authorization": f"Bearer {self.api_key}",
			"Accept": "application/json",
		}
		if data is not None:
			headers["Content-Type"] = "application/json"

		for attempt in range(self.max_retries + 1):
			# Every attempt (including retries) goes through the limiter.
			self.limiter.wait()
			self.requests_made += 1
			request = urllib.request.Request(url, data=data, headers=headers, method=method)

			try:
				with urllib.request.urlopen(request, timeout=self.timeout) as response:
					body = response.read().decode("utf-8", errors="replace")
			except urllib.error.HTTPError as exc:
				details = exc.read().decode("utf-8", errors="replace")
				message = describe_http_error(exc.code, details)
				if exc.code in RETRYABLE_STATUS and attempt < self.max_retries:
					delay = retry_delay(exc.headers, attempt)
					log(f"{message} Retrying in {delay:.1f}s (retry {attempt + 1}/{self.max_retries}).")
					time.sleep(delay)
					continue
				raise NvidiaApiError(message, status=exc.code) from exc
			except (OSError, http.client.HTTPException) as exc:
				reason = getattr(exc, "reason", None) or exc
				message = f"NVIDIA API request failed: network error: {reason}"
				if attempt < self.max_retries:
					delay = retry_delay(None, attempt)
					log(f"{message} Retrying in {delay:.1f}s (retry {attempt + 1}/{self.max_retries}).")
					time.sleep(delay)
					continue
				raise NvidiaApiError(message) from exc

			try:
				parsed = json.loads(body)
			except json.JSONDecodeError as exc:
				raise NvidiaApiError(f"NVIDIA API returned invalid JSON: {truncate(body)}") from exc
			if not isinstance(parsed, dict):
				raise NvidiaApiError(f"NVIDIA API returned an unexpected payload: {truncate(body)}")
			if parsed.get("error"):
				raise NvidiaApiError(f"NVIDIA API returned an error: {parse_error_message(body)}")
			return parsed

		raise NvidiaApiError("NVIDIA API request failed: retries exhausted.")

	def chat(self, prompt: str, max_tokens: int) -> str:
		payload = {
			"model": self.model,
			"messages": [
				{
					"role": "user",
					"content": prompt,
				}
			],
			"temperature": 0.2,
			"top_p": 0.95,
			"max_tokens": max_tokens,
			"stream": False,
		}
		data = self.request_json("POST", "/chat/completions", payload)

		choices = data.get("choices") or []
		if not choices:
			raise NvidiaApiError(f"NVIDIA API returned no choices: {truncate(json.dumps(data))}")

		choice = choices[0]
		finish_reason = choice.get("finish_reason")
		if finish_reason == "length":
			raise NvidiaApiError(
				"NVIDIA API response was truncated (finish_reason=length). "
				"Increase --max-tokens or split the input file."
			)
		if finish_reason == "content_filter":
			raise NvidiaApiError("NVIDIA API response was blocked by the content filter.")

		content = (choice.get("message") or {}).get("content") or ""
		if isinstance(content, list):
			content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
		text = THINK_PATTERN.sub("", content)
		text = strip_code_fences(text)
		if not text.strip():
			raise NvidiaApiError(f"NVIDIA API returned empty text: {truncate(json.dumps(data))}")
		return text

	def latest_model_version(self) -> tuple[dict, list[dict]]:
		"""Query the model catalog and return the newest Nemotron 3 Ultra entry plus all matches."""
		data = self.request_json("GET", "/models")
		models = data.get("data")
		if not isinstance(models, list):
			raise NvidiaApiError(f"NVIDIA API returned an unexpected /models payload: {truncate(json.dumps(data))}")

		matches = [
			entry for entry in models
			if isinstance(entry, dict) and MODEL_FAMILY_PATTERN.search(str(entry.get("id", "")))
		]
		if not matches:
			raise NvidiaApiError("No Nemotron 3 Ultra models are listed in the NVIDIA model catalog.")

		matches.sort(key=lambda entry: (int(entry.get("created") or 0), str(entry.get("id", ""))))
		return matches[-1], matches


def find_first_directive(text: str) -> re.Match[str] | None:
	return DIRECTIVE_PATTERN.search(text)


def strip_code_fences(text: str) -> str:
	stripped = text.strip()
	if not stripped.startswith("```"):
		return text

	lines = stripped.splitlines()
	if len(lines) < 3:
		return text

	if lines[0].startswith("```") and lines[-1].strip() == "```":
		return "\n".join(lines[1:-1]).strip("\n") + "\n"

	return text


def build_prompt(file_name: str, file_text: str, instruction: str) -> str:
	return (
		"You are editing a source file. "
		"Apply only the first @foez-bhai directive described below and return only the full updated file contents. "
		"Do not add explanations. Remove the processed @foez-bhai line from the file. "
		"If you find any spelling mistake, roast it in Rick and Morty style. "
		"Leave any other @foez-bhai directives unchanged unless the requested edit must touch nearby code.\n\n"
		f"File name: {file_name}\n"
		f"Instruction from the first @foez-bhai marker: {instruction.strip()}\n\n"
		"Current file contents:\n"
		"```text\n"
		f"{file_text}"
		"\n```\n"
	)


def ensure_processed_directive_removed(updated_text: str, instruction: str) -> str:
	updated_match = find_first_directive(updated_text)
	if updated_match and updated_match.group("instruction").strip() == instruction.strip():
		start, end = updated_match.span()
		line_end = end
		if line_end < len(updated_text) and updated_text[line_end:line_end + 1] == "\n":
			line_end += 1
		return updated_text[:start] + updated_text[line_end:]
	return updated_text


def process_file(
	input_path: Path,
	client: NvidiaClient,
	max_tokens: int,
	output_path: Path | None = None,
) -> tuple[Path, int]:
	current_text = input_path.read_text(encoding="utf-8")
	if output_path is None:
		output_path = input_path.with_name(f"nemotron.{input_path.name}")
	directives_applied = 0

	while True:
		match = find_first_directive(current_text)
		if not match:
			break

		instruction = match.group("instruction").strip()
		if not instruction:
			raise RuntimeError("Found an @foez-bhai marker without any instruction text on the same line.")

		prompt = build_prompt(input_path.name, current_text, instruction)
		updated_text = client.chat(prompt, max_tokens)
		updated_text = ensure_processed_directive_removed(updated_text, instruction)
		if updated_text == current_text:
			raise RuntimeError(f"Model did not change the file for directive: {instruction}")
		current_text = updated_text
		directives_applied += 1

	if not directives_applied:
		raise RuntimeError("No @foez-bhai directives were found in the input file.")

	output_path.write_text(current_text, encoding="utf-8")
	return output_path, directives_applied


def print_latest_version(client: NvidiaClient) -> None:
	latest, matches = client.latest_model_version()
	latest_id = latest.get("id")
	print(f"Latest Nemotron 3 Ultra version: {latest_id}")
	created = latest.get("created")
	if created:
		print(f"Published: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(int(created)))}")
	if latest.get("owned_by"):
		print(f"Owner: {latest['owned_by']}")
	if len(matches) > 1:
		print("All available Nemotron 3 Ultra versions:")
		for entry in matches:
			print(f"  - {entry.get('id')}")
	if latest_id != client.model:
		log(f"Note: configured model '{client.model}' differs from the latest listed version '{latest_id}'.")


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(
		description=(
			"Apply @foez-bhai directives in a text file using Nemotron 3 Ultra 550B A55B and write the result "
			"to nemotron.<original-name>, or print the latest Nemotron 3 Ultra version with --latest-version."
		)
	)
	parser.add_argument(
		"input_file",
		nargs="?",
		help="Path to the input file that contains @foez-bhai directives.",
	)
	parser.add_argument(
		"-o",
		"--output",
		help="Path to the output file. Defaults to nemotron.<original-name> in the input file directory.",
	)
	parser.add_argument(
		"--latest-version",
		action="store_true",
		help="Fetch the latest Nemotron 3 Ultra model version from the NVIDIA API catalog and print it.",
	)
	parser.add_argument(
		"--api-key",
		default=None,
		help=f"NVIDIA API key. Defaults to the {API_KEY_ENV} environment variable (GitHub Actions secret).",
	)
	parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Model to use. Default: {DEFAULT_MODEL}")
	parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"API base URL. Default: {DEFAULT_BASE_URL}")
	parser.add_argument(
		"--min-interval",
		type=float,
		default=DEFAULT_MIN_INTERVAL,
		help=(
			f"Minimum seconds between API requests. Default/minimum: {MIN_ALLOWED_INTERVAL} "
			f"({MAX_REQUESTS_PER_MINUTE} requests per minute)."
		),
	)
	parser.add_argument(
		"--max-retries",
		type=int,
		default=DEFAULT_MAX_RETRIES,
		help=f"Retries for transient errors (429/5xx/network). Default: {DEFAULT_MAX_RETRIES}",
	)
	parser.add_argument(
		"--max-tokens",
		type=int,
		default=DEFAULT_MAX_TOKENS,
		help=f"Maximum tokens in each model response. Default: {DEFAULT_MAX_TOKENS}",
	)
	parser.add_argument(
		"--timeout",
		type=float,
		default=DEFAULT_TIMEOUT,
		help=f"Per-request timeout in seconds. Default: {DEFAULT_TIMEOUT}",
	)
	args = parser.parse_args()
	if not args.latest_version and not args.input_file:
		parser.error("an input_file is required unless --latest-version is given.")
	return args


def main() -> int:
	limiter: RateLimiter | None = None
	try:
		args = parse_args()

		api_key = (args.api_key or os.environ.get(API_KEY_ENV, "")).strip()
		if not api_key:
			print(f"No API key provided. Set the {API_KEY_ENV} environment variable or pass --api-key.", file=sys.stderr)
			return 1

		if args.min_interval < 0:
			print("--min-interval must be non-negative.", file=sys.stderr)
			return 1
		if args.min_interval < MIN_ALLOWED_INTERVAL:
			log(
				f"--min-interval {args.min_interval} would exceed {MAX_REQUESTS_PER_MINUTE} requests/minute; "
				f"using {MIN_ALLOWED_INTERVAL} instead."
			)
		if args.max_retries < 0:
			print("--max-retries must be non-negative.", file=sys.stderr)
			return 1
		if args.max_tokens <= 0:
			print("--max-tokens must be positive.", file=sys.stderr)
			return 1
		if args.timeout <= 0:
			print("--timeout must be positive.", file=sys.stderr)
			return 1

		limiter = RateLimiter(MAX_REQUESTS_PER_MINUTE, RATE_WINDOW_SECONDS, args.min_interval)
		client = NvidiaClient(
			api_key,
			args.model,
			args.base_url,
			limiter,
			args.max_retries,
			args.timeout,
		)

		if args.latest_version:
			try:
				print_latest_version(client)
			except Exception as exc:
				print(str(exc), file=sys.stderr)
				return 1
			if not args.input_file:
				return 0

		input_path = Path(args.input_file).expanduser().resolve()
		if not input_path.is_file():
			print(f"Input file does not exist: {input_path}", file=sys.stderr)
			return 1

		output_path = None
		if args.output:
			output_path = Path(args.output).expanduser().resolve()
			output_path.parent.mkdir(parents=True, exist_ok=True)

		try:
			output_path, directives_applied = process_file(input_path, client, args.max_tokens, output_path)
		except Exception as exc:
			print(str(exc), file=sys.stderr)
			return 1

		print(
			f"Created {output_path} applying {directives_applied} directive(s) "
			f"with {client.requests_made} Nemotron request(s)."
		)
		return 0
	finally:
		if limiter is not None:
			limiter.cooldown()


if __name__ == "__main__":
	raise SystemExit(main())
