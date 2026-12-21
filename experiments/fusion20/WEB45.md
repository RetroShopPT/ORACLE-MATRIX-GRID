# ARM64 v45 — verified numeric execution over isolated HTTP (2026-12-21)

Hypothesis: strict recognition of the existing v45 result-only translation grammar can
avoid unresolved requests via already-verified integer execution, without changing
the model, production gateway, or training data. The source CPU, M68K instruction,
ARM64 instruction, register mapping, flag exclusion, operand range and result
register must all match; all other queries fall through unchanged. This **only**
covers execution, not choice questions, full instruction semantics, flags, timing,
or arbitrary translation. No generated code is executed.

Windows: reviewed local v45 catalogue contains 30,000 rows over train/validation/test
(9,000 numeric execution rows recognized). Generated 100 new numeric cases, ten
per operation, excluding the projected operand keys from those execution rows,
all 60 practice rows, and recognized v42 records (500/20,000 M68K/ARM64 rows).
Zero known projected collisions; the unrecognized v42 rows and other frozen
experimental packs/legacy lineage are not certified disjoint. The latter packs
were not opened or re-evaluated. This is a separate deterministic route probe,
not an independent model holdout. The report's catalogue/batch/split fingerprints
were verified. A compiled existing C11 reference independently agreed on
100/100 results. No exercise was archived or added to training.

Same real local HTTP handler, paired alternating requests, warm-up, JSON and SSE
for each case, same admission and stub fallback, 200 responses per route:

| Metric | Before | Candidate |
|---|---:|---:|
| Exact numeric answers | 0/200 | 200/200 |
| Stub fallback | 200/200 | 0/200 |
| Total P50 / P95 / P99 (ms) | 1.613 / 1.997 / 18.613 | 2.358 / 2.665 / 3.405 |
| SSE TTFT P50 / P95 / P99 (ms) | 1.488 / 1.803 / 2.095 | 2.235 / 2.584 / 3.018 |

Three unit tests, 12 HTTP admission/fallback controls and 12 earlier M68K/flag
checks passed. The baseline intentionally substitutes a stub for model inference;
**0/200 is not model accuracy**. Median and P95 increased; the P99 difference is
not proof of service speedup. No live chat or model generation measured. The
latest inspected historical v45 report had validation 4/10 → 4/10, test 6/10 →
5/10 (one regression), no accepted candidate. No new training in this experiment.

The candidate remains in an isolated Windows lab, behind a caller-supplied
resource admission callback. The benchmark obtained the existing shared worker
lock naturally. No models, production files, task configuration or practice pack
changed. The five-minute coordinator naturally queued three distinct pending
evaluations and checked both practice packs (60/60); deferrals when the lock
was occupied were respected. This resolves the deterministic route feasibility
subtask only; model learning, real inference latency and session-independent
startup remain open.

## Reproduce

Copy gateway_trace45.py, test_gateway_trace45.py, verify_web45.py and the existing
reference.c into a fresh experiment directory under the authorized Windows
oracle-fusion folder. Prior experimental fusion20-web44/evolution-lab, existing
olie53 compiler/worker, olie-technical-v21 catalogue, research-v4 local HTTP
handler and reviewed local interpreter are prerequisites; no public datasets
or confidential runtime configuration are distributed. Use the existing
evolution-lab directory on PYTHONPATH for the unit test and invoke the verifier
with a local v45 report path. The verifier checks pause, priority and the existing
XLD lock before the benchmark; it fails closed on lock timeout.

Next: validate real model-only versus assisted latency/accuracy under the
existing resource gates on a separately frozen numeric probe, excluding the
known prior experimental packs. Diagnose execution vs selection separately;
do not repeat the rejected answer-only training or promote the route automatically.
