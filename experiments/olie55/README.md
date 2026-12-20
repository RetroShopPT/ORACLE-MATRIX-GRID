# OLIE 5.5 Windows CPU execution pilot

Stacked on OLIE 5.4. Use a trusted local project snapshot and trusted toolchains only. This compiles and runs native code. Put this directory under the grid root as olie55. Requires the 5.3 worker, 5.4 results and pinned Moira checkout, Musashi from lab46, Unicorn from lab46/vendor and the same Windows LLVM, CMake and Ninja environment. Run setup.py using the grid venv for first build or reference refresh. After validation run install.py once. This extends the 5.3 S4U task. Place PAUSE in olie55 to skip, or compare and restore olie53/worker.pre55 to uninstall. No automatic promotion.

The hourly cycle rebuilds on tracked project, driver or candidate changes. Run setup.py again after toolchain, Musashi or Moira changes. Independent daily-seeded inputs, raw micro timings in latest.json and overflow evidence in overflow.json. Full bus CPU suite on change or after 24 hours, timings in suite.json. Check validated.json timestamp for successful completion. Failed runs may leave earlier or partial reports.

## Coverage
Actual single-step Musashi and Moira M68000 execution vs original and MUL/DIV candidate Faithful bus CPU. Compare D0, D1, A0, A1, PC and XNZVC for 256 inputs each on ten fixed forms (MULU/S, DIVU/S, EXG DD/AA/DA, CMPM B/W/L). Normal division has nonzero divisor and representable quotient. CMPM uses fixed addresses. ARM64 generated via freestanding C and Clang, run under Unicorn, uses supplied memory values for CMPM. The ARM helpers are valid only on this domain. Not full CPU, exception, cycle or memory trace equivalence.

Seed 20807: all 2560 normal cases matched. Separate 256 DIV overflow cases exclude ARM. Original and candidate agreed. Musashi differed from original in C on 128 cases. Moira differed in N on 128 and Z on 128. 224 raw disagreements across references. Keep for review. No zero-divisor tests.

## Windows performance
Clang -O2. Synthetic workload with guest CPU, bus and test fixture overhead, 256 runs of 768 instructions per sample. Fixed repeating 12 instructions including one MULU and one DIVU. Warmup then 11 alternating timed pairs per batch. Three observed medians in ns per guest instruction:

| Original | Candidate | Time change |
| --- | --- | --- |
| 581.164 | 552.081 | -5.00% |
| 587.975 | 558.983 | -4.93% |
| 555.817 | 546.459 | -1.68% |

neo68k_bus_cpu_test executable including process overhead. Four alternating pairs per batch, seconds per run:

| Original median | Candidate median | Time change |
| --- | --- | --- |
| 6.710 | 6.520 | -2.83% |
| 6.949 | 6.989 | +0.57% |

Mixed evidence. No proven global application speedup. No native ARM performance measurement. No production changes.