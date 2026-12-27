#!/bin/bash

################################################################################
# regression.sh
# Simple CI/regression runner for the ariane testbench.
################################################################################

################################################################################
# FUNCTIONS
################################################################################

# ci_simulate <TOP> <TEST> <COUNT>
# Run a single test via `make simulate`, exit 1 immediately on failure/error/fatal.
ci_simulate () {
  tests_run=$((tests_run + 1))
  start_time=$(date +%s)
  # Print a timestamped, colored status message (yellow) without newline
  echo -n -e " $(date +%x\ %H:%M:%S) - \033[1;33mSIMULATING TOP:$1 TEST:$2 COUNT:$3\033[0m"
  # Run the make simulate target quietly. STDERR/STDOUT are redirected to /dev/null
  make -s simulate TOP="$1" TEST="$2" COUNT="$3" DEBUG=0 GUI=0 VCD=0 COV=0 > /dev/null 2>&1
  sim_status=$?
  end_time=$(date +%s)
  time_diff=$((end_time - start_time))

  issues=$(grep -s -r -n -E "TEST FAILED|ERROR:|Fatal:" ./log || true)
  if [ "$sim_status" -ne 0 ] || [ -n "$issues" ]; then
    echo -e "\033[1G\033[1;31mFAIL!\033[0m ($time_diff seconds)   \033[21G - \033[1;33mSIMULATING TOP:$1 TEST:$2 COUNT:$3\033[0m"
    mkdir -p ./log
    total_time=$((end_time - regression_start))
    echo -e ""
    echo -e "\033[1;31m_______________________ REGRESSION FAILED _______________________\033[0m"
    echo -e "Failed at : TOP:$1 TEST:$2 COUNT:$3"
    echo -e "Tests run : $tests_run"
    echo -e "Duration  : ${total_time}s"
    if [ "$sim_status" -ne 0 ] && [ -z "$issues" ]; then
      echo -e "Reason    : make simulate exited with status $sim_status"
      printf '%s\n' "$issues"
      echo "make simulate exited with status $sim_status (TOP:$1 TEST:$2 COUNT:$3)" > ./log/ci_issues.log
    else
      printf '%s\n' "$issues" > ./log/ci_issues.log
      echo -e "\nIssues found:"
      printf '%s\n' "$issues"
    fi
    echo -e "\033[1;31m_________________________________________________________________\033[0m"
    exit 1
  fi

  # Print Done in green with elapsed time
  echo -e "\033[1G\033[1;32mDone!\033[0m ($time_diff seconds)   \033[21G - \033[1;33mSIMULATING TOP:$1 TEST:$2 COUNT:$3\033[0m"
}

################################################################################
# CLEANUP
################################################################################

# Start a timer for the cleanup step
start_time=$(date +%s)
clear
# Inform the user we're cleaning temporary files (colored yellow)
echo -n -e " $(date +%x\ %H:%M:%S) - \033[1;33mCLEANING UP TEMPORARY FILES\033[0m"
# Use the project's Makefile to perform a full clean. Output is suppressed.
make -s clean_full > /dev/null 2>&1
end_time=$(date +%s)
time_diff=$((end_time - start_time))
echo -e "\033[1G\033[1;32mDone!\033[0m ($time_diff seconds)   \033[21G - \033[1;33mCLEANING UP TEMPORARY FILES\033[0m"

################################################################################
# SUBMODULE SETUP
################################################################################

start_time=$(date +%s)
echo -n -e " $(date +%x\ %H:%M:%S) - \033[1;33mSETTING UP SUBMODULES\033[0m"
git submodule deinit -f . &> /dev/null
( git submodule update --init --depth 1 || true ) &> /dev/null
end_time=$(date +%s)
time_diff=$((end_time - start_time))
echo -e "\033[1G\033[1;32mDone!\033[0m ($time_diff seconds)   \033[21G - \033[1;33mSETTING UP SUBMODULES\033[0m"

################################################################################
# SIMULATE
################################################################################

regression_start=$(date +%s)
tests_run=0

source regression_list

################################################################################
# SUMMARY
################################################################################

total_time=$(($(date +%s) - regression_start))
mkdir -p ./log
: > ./log/ci_issues.log

warnings=$(grep -s -r -n "WARNING:" ./log || true)
warning_count=0
if [ -n "$warnings" ]; then
  warning_count=$(printf '%s\n' "$warnings" | wc -l)
fi

echo -e ""
echo -e "\033[1;32m_______________________ REGRESSION SUMMARY ______________________\033[0m"
echo -e "Status    : \033[1;32mPASSED\033[0m"
echo -e "Tests run : $tests_run"
echo -e "Duration  : ${total_time}s"
echo -e "Warnings  : $warning_count"
if [ "$warning_count" -gt 0 ]; then
  echo -e "\nWarnings:"
  printf '%s\n' "$warnings"
fi
echo -e "\033[1;32m_________________________________________________________________\033[0m"
