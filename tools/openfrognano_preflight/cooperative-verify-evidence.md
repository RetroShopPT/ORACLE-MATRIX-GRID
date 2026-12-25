# Bounded cooperative verification across short resource windows

Single experimental hypothesis: retain the existing full pin verifier's open
streams/hash state during temporary resource denial, rather than restart the
verification. No worker lease is held during verification or suspension; no
reads/hashes occur during suspension. Explicit pause/owner conflict or deadline
terminates the attempt. The outer caller retains the experimental profile lock.
No cached receipt is trusted; a process crash requires re-verification. File
identity/metadata snapshots reject ordinary concurrent mutations (the profile
must be trusted; this is not protection against a hostile local writer).

## Same synthetic fixture

Prior verifier: 0/1 complete runs under a scripted three-check denial.
Cooperative verifier: 1/1 complete with identical validated inventory, one
suspension, 3 simulated seconds. Six new regression groups (pause, deadline,
permanent denial, mutation, no-wait and resume); Windows 45/45, independent
Linux sandbox 41/41 groups (four preflight groups not installed in sandbox).

## Windows experimental result, 2026-12-25 UTC

Previous attempt: resource deferral, no complete inventory and no invocation.
Candidate: completed all 56 files / 1,442,369,309 staged bytes against both
pinned ZIPs / 780,986,837 archive bytes. Two suspensions, 153.031 s suspended,
191.140 s verification including wait (38.109 s excluding reported suspension),
191.562 s total. Different resource windows; not a controlled latency comparison.
After complete verification, the existing priority/worker/coordinator locks
were acquired and CLI version exited 0. No GPU enumeration or model inference
was attempted: the old parser rejected the actual version format.

Observed version: `version: 1.2.0-dev (build 13368, commit 7b923e60a)`.
The immutable [upstream b13368 commit](https://github.com/ggml-org/llama.cpp/commit/7b923e60af99239b876f33c192b736623ab573cf)
matches the reported abbreviated commit. Correct the parser against that
specific build and revision with negative fixtures before the next bounded probe.
Do not weaken the version contract or treat executable version success as CUDA
compatibility or model quality. No download/extraction, weights, dataset
admission, production change, restart, merge or promotion.
