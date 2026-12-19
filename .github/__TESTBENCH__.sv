`define PASSED_CASES TESTBENCH_CONTROL::passed_cases
`define FAILED_CASES TESTBENCH_CONTROL::failed_cases
`define TOP_NAME TESTBENCH_CONTROL::top_name
`define TEST_NAME TESTBENCH_CONTROL::test_name
`define TEST_COUNT TESTBENCH_CONTROL::test_count
`define VCD TESTBENCH_CONTROL::vcd
`define DEBUG TESTBENCH_CONTROL::debug

`define NOTE_CASE(__RESULT__, __DEBUG__=0, __MESSAGE__=())                                         \
begin                                                                                              \
  if (``__RESULT__``) begin                                                                        \
    `PASSED_CASES++;                                                                               \
    if ((``__DEBUG__`` <= `DEBUG)) begin                                                           \
      $write("\033[0;32mPASS\033[0m [%0t] ", $realtime);                                           \
      $display ``__MESSAGE__`` ;                                                                   \
    end                                                                                            \
  end else begin                                                                                   \
    `FAILED_CASES++;                                                                               \
    $write("\033[0;31mFAIL\033[0m [%0t] ", $realtime);                                             \
    $display ``__MESSAGE__`` ;                                                                     \
  end                                                                                              \
end                                                                                                \


`define TESTBENCH_SETUP                                                                            \
initial $display("\033[7;38m################ TEST STARTED ################\033[0m");               \
import TESTBENCH_CONTROL::*;                                                                       \
                                                                                                   \
covergroup test_report_group with function sample (bit case_ok);                                   \
  coverpoint case_ok {bins pass = {1}; illegal_bins fail = {0};}                                   \
endgroup                                                                                           \
test_report_group test_report = new();                                                             \
                                                                                                   \
initial begin                                                                                      \
  $timeformat(-9, 0, "ns");                                                                        \
  `TOP_NAME = $sformatf("%m");                                                                     \
  if (!$value$plusargs("TN=%s", `TEST_NAME)) `TEST_NAME = "default";                               \
  if (!$value$plusargs("TC=%d", `TEST_COUNT)) `TEST_COUNT = 1;                                     \
  if (!$value$plusargs("VCD=%d", `VCD)) `VCD = 0;                                                  \
  if (`VCD) $dumpfile($sformatf("%s.vcd", `TOP_NAME));                                             \
  if (`VCD) $dumpvars(0);                                                                          \
  if (!$value$plusargs("DEBUG=%d", `DEBUG)) `DEBUG = 0;                                            \
  $display("SIMULATING TOP: %s, TEST: %s, COUNT: %0d, VCD: %0d, DEBUG: %0d",                       \
            `TOP_NAME, `TEST_NAME, `TEST_COUNT, `VCD, `DEBUG);                                     \
end                                                                                                \
                                                                                                   \
final begin                                                                                        \
  $display("\033[7;38m################# TEST ENDED #################\033[0m");                     \
  $display("PASSED CASES: %0d, FAILED CASES: %0d", `PASSED_CASES, `FAILED_CASES);                  \
                                                                                                   \
  if (`FAILED_CASES == 0 && `PASSED_CASES != 0) begin                                              \
    $display("\033[1;32mTEST PASSED\033[0m");                                                      \
    test_report.sample(1);                                                                         \
  end else begin                                                                                   \
    $display("\033[1;31mTEST FAILED\033[0m");                                                      \
    test_report.sample(0);                                                                         \
  end                                                                                              \
end                                                                                                \


package TESTBENCH_CONTROL;

  // Counter for the number of passed test cases
  static longint passed_cases;
  // Counter for the number of failed test cases
  static longint failed_cases;

  // Name of the top module being simulated
  static string top_name;
  // Name of the test being executed, can be set via command line argument "TN"
  static string test_name;
  // Number of test iterations to run, can be set via command line argument "TC"
  static int test_count;
  // Flag to indicate whether to generate VCD file, can be set via command line argument "VCD"
  static int vcd;
  // Flag to indicate whether to enable debug mode, can be set via command line argument "DEBUG"
  static int debug;

endpackage
