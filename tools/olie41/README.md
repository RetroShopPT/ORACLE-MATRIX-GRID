# OLIE 4.1 numeric traces

Installed on WINDOWS-01 under olie-technical-v21. This is a version-specific patch for the existing private runtime, not a standalone trainer. Run test41.py in a temporary checkout. Place the scripts in the existing worker directory and run install_teacher41.py followed by install_worker41.py with that directory as working directory. Both installers enforce original file hashes and keep exclusive .before41 backups. Revert only between cycles with the matching runtime and preserve the new run history separately.

The existing combined task picks up the changes on its next invocation. Keep the redundant C68K task disabled. The original 36 slots are preserved. Cycle 37 starts generation 1, cycle 637 starts generation 2 and so on. Each generation contains 600 batches with 80 training, 10 validation and 10 test prompts. A single training pass per batch limits GPU contention. Only accepted same-generation experimental adapters may seed later runs. Automatic production promotion remains disabled.

Generation 1 SHA256 936b03f9e9a074993e84b7d3c0b62b2892f3c3f51a86747856d630fc449f73b9. Arithmetic, subtraction, XOR, AND and OR are represented across eight domains. Prompts are unique, but the same mathematical families recur across splits. This measures numeric traces, not open-ended code generation. Validation and test scores both influence experimental adapter retention. The test score is not a blind deployment benchmark.

The generated bank is deterministic and created on demand by the scheduled worker. Older banks and reports are retained. The bound is 100000 generations, subject to resource limits, disk space, existing worker safety checks and human review after failures. No guarantee of uninterrupted execution. The dry rollover test builds two banks and checks counts, no duplicate prompt between generations and reproducibility.

The teacher now requests shorter JSON fields with a larger output budget. Unparseable or truncated content goes to a .invalid marker for manual review and is never approved. Valid negative verdicts are preserved. No production model or private dataset is included.

Windows verification: cycle 37 C completed 80 samples, 40 optimizer updates. Validation 1/10 to 4/10, test 0/10 to 4/10, no measured regressions. Experimental adapter saved. Rollover test passed locally and on Windows.
