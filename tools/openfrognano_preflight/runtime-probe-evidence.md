# OpenFrogNano: staged runtime integrity and bounded enumeration

Evaluation only; no model download, weight evaluation or routing change.

## Comparison

A five-case synthetic fixture uses the same staged ZIP/runtime tree for both
checks. Existing presence + expected size checks correctly classify 2/5;
pinned archive verification, complete tree allowlist and byte comparison
classify 5/5. Same-size mutation, extra DLL, and altered source ZIP are rejected.
The exact and missing-file cases agree. Reproduce with
`python compare_runtime_probe.py`.

Regression suites passed 39/39 on Windows (including the four preflight groups)
and 35/35 in the independent Linux sandbox (without those four groups);
nine new runtime-probe groups cover exact content, tampering, malformed/missing
device output, revision mismatch, gate denial and bounded command failures.

The release tag b13368 implements `--list-devices` in
[common/arg.cpp](https://github.com/ggml-org/llama.cpp/blob/b13368/common/arg.cpp);
its enumeration block reports device name, description, total and free MiB.
The probe accepts only its expected RTX 4000 CUDA device and adequate reserve,
runs two fixed commands with five-second per-command timeouts, and requires
the caller to hold the existing cooperative lease. Enumeration is not inference.

## Actual Windows attempt (2026-12-25 UTC)

The prior staged runtime contained 56 files, 1,442,369,309 bytes from two pinned
archives. In the new bounded attempt the worker lock was initially occupied;
a positive observation became available, but the gate changed during complete
byte verification. The attempt stopped after 115.875 seconds including wait;
no verified-complete inventory, actual lease, CLI execution or GPU enumeration
was recorded. No model latency, precision or learning result exists.

Next: preserve verified progress for large offline verification safely across
short resource windows (without trusting unverified cached records or changing
the active resource policy), then perform the actual bounded runtime probe.
No repeated download/extraction, deployment, merge or promotion.
