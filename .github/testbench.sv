/*

@#nemotron, describe the testbench here

@#nemotron, mention the level of different debugs

| TEST NAME | DATE       | AUTHOR          | DESCRIPTION                                           |
|-----------|------------|-----------------|-------------------------------------------------------|  
| TC_001    | YYYY-MM-DD | __AUTHOR_NAME__ | Test description goes here                       |
| TC_002    | YYYY-MM-DD | __AUTHOR_NAME__ | Test description goes here                       |

| REVISION | DATE       | AUTHOR          | DESCRIPTION                                            |
|----------|------------|-----------------|--------------------------------------------------------|
| 0.1      | YYYY-MM-DD | __AUTHOR_NAME__ | Initial version                                        |
| 1.0      | YYYY-MM-DD | __AUTHOR_NAME__ | Stable release                                         |

Author : __AUTHOR_NAME__ (__AUTHOR_EMAIL__)
This file is part of adnsemicon/__REPO_NAME__
Copyright (c) __YEAR__ ADN Semiconductors
Licensed under the MIT License
See LICENSE file in the project root for full license information

*/

/*
|              ____ _       _           _  __     __         _       _     _                       |
|             / ___| | ___ | |__   __ _| | \ \   / /_ _ _ __(_) __ _| |__ | | ___  ___             |
|            | |  _| |/ _ \| '_ \ / _` | |  \ \ / / _` | '__| |/ _` | '_ \| |/ _ \/ __|            |
|            | |_| | | (_) | |_) | (_| | |   \ V / (_| | |  | | (_| | |_) | |  __/\__ \            |
|             \____|_|\___/|_.__/_\__,_|_|    \_/ \__,_|_| _|_|\__,_|_.__/|_|\___||___/            |
|                       ( _ )   |  ___|   _ _ __   ___| |_(_) ___  _ __  ___                       |
|                       / _ \/\ | |_ | | | | '_ \ / __| __| |/ _ \| '_ \/ __|                      |
|                      | (_>  < |  _|| |_| | | | | (__| |_| | (_) | | | \__ \                      |
|                       \___/\/ |_|   \__,_|_| |_|\___|\__|_|\___/|_| |_|___/                      |

+===============+=========+========================================================================+
| Macro         | Type    | Description                                                            |
+===============+=========+========================================================================+
| `PASSED_CASES | longint | Counter for the number of passed test cases                            |
+---------------+---------+------------------------------------------------------------------------+
| `FAILED_CASES | longint | Counter for the number of failed test cases                            |
+---------------+---------+------------------------------------------------------------------------+
| `TOP          | string  | Name of the top module being simulated                                 |
+---------------+---------+------------------------------------------------------------------------+
| `TEST         | string  | Name of the test being executed, can be set via command line argument  |
|               |         | `TEST` (default `"default"`)                                           |
+---------------+---------+------------------------------------------------------------------------+
| `COUNT        | int     | Number of test iterations to run, can be set via command line argument |
|               |         | `COUNT` (default `1`)                                                  |
+---------------+---------+------------------------------------------------------------------------+
| `VCD          | int     | Flag to indicate whether to generate VCD file, can be set via command  |
|               |         | line argument `VCD` (default `0`)                                      |
+---------------+---------+------------------------------------------------------------------------+
| `DUMPVARS     | int     | Hierarchy depth to include in the VCD dump, passed to `$dumpvars`;    |
|               |         | can be set via compile-time macro (default `0`, all levels)           |
+---------------+---------+------------------------------------------------------------------------+
| `DEBUG        | int     | Flag to indicate whether to enable debug mode, can be set via command  |
|               |         | line argument `DEBUG` (default `0`)                                    |
+---------------+---------+------------------------------------------------------------------------+


`NOTE_CASE(__RESULT__, __DEBUG__, (__MESSAGE__))

Arguments:

  * __RESULT__ (required): The condition you're checking (e.g., out == expected).

  * __DEBUG__ (optional): A verbosity threshold for printing passing results.

  * __MESSAGE__ (optional): Extra text/formatting to include in the log. The extra parentheses
    around (__MESSAGE__) usually mean you can pass a $display-style format string with arguments.
    Because arguments are positional, you must include __DEBUG__ if you pass __MESSAGE__.

What happens at runtime:

  * When __RESULT__ is true: It increments `PASSED_CASES. It prints a green PASS line with the
    current simulation time ($realtime) only if __DEBUG__ <= DEBUG` (so lower numbers print at lower
    verbosity, while higher numbers stay quiet unless you turn up global debug logging).

  * When __RESULT__ is false: It increments `FAILED_CASES and always prints a red FAIL line with
  $realtime, regardless of the debug level.

Example usage:
  1. Result only
  `NOTE_CASE(data_out == expected);

  2. Result + debug level (prints PASS only if global `DEBUG >= 2)
  `NOTE_CASE(data_out == expected, 2);

  3. Result + debug level + custom message (__DEBUG__ is required here)
  `NOTE_CASE(data_out == expected, 1, ("Mismatch at addr %0h: got %0h", addr, data_out));

*/

module testbench_model;

  `TESTBENCH_SETUP

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // IMPORTS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // LOCALPARAMS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // TYPEDEFS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // SIGNALS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // VARIABLES
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // INTERFACES
  //////////////////////////////////////////////////////////////////////////////////////////////////

  // For details see: 
  // https://github.com/adnsemicon/adn_common/blob/main/document/interface/adn_common_clock_reset_if.md
  adn_common_clock_reset_if ctrl_if ();

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // CLASSES
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // ASSIGNMENTS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // RTLS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // METHODS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // SEQUENTIALS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  //////////////////////////////////////////////////////////////////////////////////////////////////
  // PROCEDURALS
  //////////////////////////////////////////////////////////////////////////////////////////////////

  initial begin  // main initial

    ctrl_if.apply_reset();
    ctrl_if.start_clock();

    ctrl_if.wait_cycles(10);

    `NOTE_CASE(1, 0, ("Basic check passed"));
    `NOTE_CASE(0, 0, ("Example failure"));

    $finish;

  end

endmodule
