# Explicit continuation after a pre-inference lease refusal

A write-once evaluation receipt records a refusal by the existing lease
factory. A legacy existence check treats it like a completed evaluation
and blocks the next supervised attempt, even though no model was loaded
and no pair completed. An errno of EACCES does **not** establish why
acquisition failed; it may reflect permissions or another refusal.

This opt-in experiment qualifies only the observed strict legacy shape:
worker EACCES, status deferred, no lease, model evaluation, training,
promotion, or completed pairs; exactly the known keys; matching report,
holdout and result pins; previous process explicitly confirmed finished.
Unknown schemas, incomplete/corrupt receipts, terminal or partial
evaluations, other lease labels/errors, and ambiguous types fail closed.
It makes no inference about other failure types.

Copy only the 11 exact allowlisted, byte-pinned evaluator artifacts into
one deterministic sibling directory created exclusively. Re-read all
copies and original pins, then publish the readiness manifest last with
the write-once helper. The original receipt and artifacts are untouched.
A partial successor cannot be used; it is retained for inspection.
A second preparation of the same predecessor refuses, not reuses.
Before future execution, revalidate original and copied pins, manifest,
absence of pause/result, process completion and absence of duplicate
work; independently verify current resources and acquire the existing
leases through the evaluator. Preparation is never permission to run.
No automatic retries, new scheduler, lock changes, or promotion.

## Evidence — 2026-12-26

Paired synthetic baseline (original existence guard) and candidate
(preparation plus verified readback), 16 identical receipts per path.
8 known worker refusals and 8 negative cases, alternating execution
order. Original receipts were byte-identical after each pair.

| Metric | Baseline | Candidate |
|---|---:|---:|
| Eligible continuations prepared and verified | 0/8 | 8/8 |
| Negative cases rejected | 8/8 | 8/8 |
| Unexpected decisions | 8 | 0 |
| Windows P50 ms | 0.1280 | 1.0560 |
| Windows P95 ms | 0.1669 | 604.0311 |
| Independent Linux P50 ms | 0.0091 | 0.4453 |
| Independent Linux P95 ms | 0.4791 | 6.4578 |

21/21 tests on Windows and independent Linux. Includes corrupted and
duplicate-key JSON, incomplete/terminal receipts, invalid type alias,
nonmatching pins, active process/paused source, duplicate preparation,
interruption before readiness manifest, tampering, attempted successor,
and predecessor modification. Baseline only queries name existence;
candidate performs hashing, exclusive copying, fsync, commit and
readback. Timing reflects different work and small samples, not a
latency improvement or model benchmark.

One actual local pre-inference refusal was independently read back,
preserved and a hash-identical isolated continuation was prepared.
It was **not run**. Real holdout, paths, report, hashes and settings
are deliberately not in this repository. No accuracy or learning claim.

## Reproduction

Run in this directory alongside the pinned `publish_once.py`:

    python -B -m unittest -v test_continuation
    python -B bench_continuation.py /existing/isolated/parent

All fixtures are original synthetic bytes. Caller is responsible for
trusted local directories, provenance, resource gates, independent
completion confirmation, identical evaluator configuration and actual
lease ownership at execution time. The helper is not an OS sandbox,
hostile-filesystem defense, or a scheduler. It does not repair corrupted
terminal receipts or guarantee power-loss durability. Discard the new
experimental profile/branch for rollback; no production file is changed.
