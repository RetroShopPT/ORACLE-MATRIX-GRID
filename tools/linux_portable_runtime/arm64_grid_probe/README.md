# ARM64 block regression on MATRIX GRID (fixed probe v1)

This is the deployment kit for the existing M2 authenticated queue, not a second coordinator.
No arbitrary network-supplied code, compiler arguments, prompts, credentials, training inputs,
or new listener are accepted. The fixed 60,000-case corpus (59,998 unique prompts) is
synthetic, result-only, and not a native ARM64 execution or model-learning benchmark.

## Recorded validation — 2026-12-21

- Linux: 60,000/60,000 against compiled C reference, Python result digest checked against a pinned hash.
- Isolated comparison (5 paired runs): single worker median 198.68 ms, two workers 136.15 ms,
  1.459x throughput. The production end-to-end fixed job is a different measurement.
- Actual M2 job: Linux assignment, 756 ms execution, authenticated completion state
  `digest_verified`, one request, zero queued/leased after completion.
- Worker service measured 92.4 MiB memory peak, 1.570 s wall time including authentication/poll.
- Both platforms passed protocol tests and Windows passed periodic admission tests.
- No models promoted; no training; no test rows incorporated into training.

## Review and staging

1. Start from exactly the reviewed M2 source with SHA256
   `8dce88fe75a253940c2ff86c025eda426aa4427feafa9b4d293e2b0d31ac2d4a`.
   Copy the source and periodic coordinator into an isolated folder.
2. Run `python -B patch_protocol.py matrix_grid_m2.py`,
   `python -B patch_periodic.py grid_periodic.py`.
   Expected patched source SHA256:
   `f2a52f2b2c55b3e5f61ef8200f879f93a5bc59d4b5e80eaa5c629ca7a368a39e`;
   periodic SHA256:
   `701b3a02a33a0200af9ae1881125e5d93d34112cc98750cf3605b8c54f2a0044`.
3. Copy the reviewed `grid_arm64_probe.py` beside the staged module. Run
   `python -B test_grid_arm64.py` on both hosts and `python -B test_tick_arm64.py`
   on the coordinator. On Linux, run the fixed probe with the approved absolute local
   clang and compare the pinned digest.
4. Back up files, require no queued or leased jobs before reloading only the existing
   authenticated transport under the existing supervisor lock. Check an authenticated
   heartbeat before admitting the new kind. No privilege elevation or changes to credentials.
5. The existing timer runs a single fixed daily regression through the enrolled Linux node.
   The stable request ID prevents repeats within the UTC day. The existing periodic
   coordinator, authenticated heartbeat, queue capacity, lease and archive are retained.
   Linux worker checks CUPS queue before starting, uses two subprocess workers, and
   remains low priority with at most two CPU cores and 512 MiB service memory.
6. Verify actual queue completion, then preserve the backup for rollback.
   To rollback, first drain the new kind, restore previous files with existing locks,
   and reload only the existing coordinator. Do not remove active leases.

The general-purpose code execution / adaptive per-job datasets scheduler remains deliberately
out of scope. Future work: individually reviewed parameterized tasks with provenance and
separate holdout evaluation; do not treat daily repeat of a fixed probe as learning.
