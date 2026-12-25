# Experimental M2 claim readiness consistency (2026-12-25)

## Hypothesis

M2 automatic admission filters heartbeats using a 60-second readiness window. The
subsequent authenticated claim used to check lease ownership and queue state, but
not the node's current ready heartbeat. A queued fixed job could be leased by a
node with absent, negative, stale, future or invalid readiness state. The normal
worker sends a heartbeat before claiming, so this is a defense at the protocol
boundary; it is **not evidence that invalid claims occurred in production**.

The isolated source generator adds the same fresh/positive readiness predicate
at the claim boundary, inside the existing authenticated SQLite transaction.
It does not alter placement, heartbeat frequency, expiry, retry, finish,
archive, queue format, identity, network or worker logic. A denied claim returns
the existing idle response and keeps queued work available; valid completions
from existing leases remain accepted even if readiness changed later.

## Reproduction (no service, live DB, credentials or network)

From a fresh isolated directory with a copy of the reviewed M2 source (SHA-256
`f2a52f2b2c55b3e5f61ef8200f879f93a5bc59d4b5e80eaa5c629ca7a368a39e`,
PR #25 protocol) run:

```sh
python -B test_claim_readiness.py baseline.py
python -B patch_claim_readiness.py baseline.py candidate.py
python -B test_claim_readiness.py candidate.py --require-safe
python -B -m unittest -v test_patch_claim_readiness
```

All queues are SQLite in-memory, packets use synthetic keys, and no programs
are launched or network destinations accessed by the benchmark. Baseline
source and candidate are kept separate; the generator refuses unknown hashes
or overwriting any output. The original source is unchanged. Generated code is
not deployed or published.

## Results

Nine distinct scenario classes, 80 repetitions each, 720 executions per run,
three repeated runs on each variant. Counts below are per run. These are
synthetic protocol flows, not 720 unique exercises or actual dispatched GRID jobs.

| Protocol behavior | Baseline | Candidate |
|---|---:|---:|
| Unready/invalid/stale scenario incorrectly leased | 480 | 0 |
| Fresh/eligible scenario leased | 240 | 240 |
| Eligible scenario incorrectly deferred | 0 | 0 |
| Recovery of refused queued work after fresh heartbeat | n/a | 480/480 |

- On separate x86-64 environment, using the exact first 230 lines of the pinned
  source (SHA-256 `faf9130fa1fd5862039a552e83707889289108c05b73920d607eb2183ef32d73`):
  baseline median 0.420 s, candidate 0.471 s (one outlier 1.838 s).
- On the Windows node in an isolated profile, same source and real authorized
  resource/lease guard: baseline median 0.835 s, candidate 1.042 s (range
  1.024–1.106 s). Candidate full source SHA-256
  `b05bad72df8616526db1a6e46a274eab5e42e617965c47b96b94bbb38033f5bf`.
  Earlier PR #25 full protocol regression passed for both variants.
- Two staging invariant tests passed; the protocol regression sequence covered
  authenticated replay, one active lease, result digest, wrong-node finish,
  idempotence, clock rollback, duplicate auto request, expiry, retry with a new
  ID and old-ID rejection. A ready-to-unready change does not invalidate a
  legitimately granted lease.
- The candidate run includes an additional genuine heartbeat/claim roundtrip
  **in memory** for refused cases, to verify no work is lost. These timings
  neither demonstrate a normal-path speedup nor measure network/Morpheus latency.

This was a bounded local protocol experiment, not end-to-end remote dispatch,
actual model learning, ARM64 execution, or change to the running scheduler.
The existing admission policy and coordinator remain unchanged. Intentional
remaining guard: a fresh heartbeat proves previously reported readiness, not
that resources remain free during all execution. The worker's resource checks
still apply. Next: review the candidate against real isolated transport/recovery
and an identified useful allowlisted task; any active gate or operational
policy change requires explicit operator approval and a documented rollback.

## Separate unchanged eligible path

`python -B bench_normal_claim.py baseline.py candidate.py` alternates order over
six independent-host paired batches of 900 eligible flows each (identical
normal path, no recovery steps). Medians 1.524 s and 1.386 s respectively;
individual baseline samples 1.310–2.201 s and candidate 1.132–1.895 s.
Substantial run-to-run variance overlaps; no reliable normal latency gain or
regression is established. This is CPU-only in-memory protocol timing, not
Windows transport or Morpheus performance. Quality/lease correctness is the
reason to consider the candidate, not these noisy timings.
