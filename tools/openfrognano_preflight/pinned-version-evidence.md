# Strict b13368 runtime version qualification

The previous actual CLI exited 0 but the old parser rejected its version string.
The immutable [b13368 commit](https://github.com/ggml-org/llama.cpp/commit/7b923e60af99239b876f33c192b736623ab573cf)
matches the reported 9-character commit abbreviation. The new parser accepts
only the exact pinned semantic version, build and commit (one version line);
legacy numeric-only or wrong-commit output is not evidence of this release.

## Same synthetic corpus

16 cases: baseline 12/16 correct; candidate 16/16 correct (two genuine-format
positives and 14 negatives). All 14 negative fixtures stop before device
enumeration, even with an exit code of zero. Windows 48/48 regression groups,
independent Linux sandbox 44/44 (four extra preflight groups on Windows).
Existing inventory, lease, timeout and gate tests preserved.

## Actual Windows execution (2026-12-25 UTC)

Complete pinned ZIP/staged-runtime byte comparison: 56 files, 1,442,369,309
staged bytes, 780,986,837 archive bytes. One suspension of 30.703 s; full
inventory 68.672 s and total 70.312 s. Different resource windows from prior
attempt, not a controlled latency comparison. Existing locks acquired and both
commands exited 0 in the verified runtime:

- `--version`: 0.031 s; reported 1.2.0-dev / build 13368 / commit 7b923e60a.
- `--list-devices`: 0.765 s; CUDA0, Quadro RTX 4000, 8191 MiB total,
  7143 MiB free in the enumeration.

The earlier run stopped before enumeration; the candidate completed both
commands. This is actual CUDA device discovery, **not** a model load, kernel
benchmark, inference, model accuracy or learning result. No weights downloaded,
no deployment, no change to production, existing gates unchanged.

Next: validate the Q4 artifact's pinned identity, license and upstream
quantization provenance before any guarded isolated download; subsequently
evaluate load/inference under existing leases. No unverified weight reuse,
automatic promotion or merge.
