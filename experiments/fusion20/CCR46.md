# M68K v46 — verified CCR decomposition (2026-12-21)

One hypothesis: split the numeric CCR answer into X, N, Z, V, C components
and use deterministic execution for the existing strict single-register
68000 grammar. The route covers 100 reviewed instruction forms (byte, word,
long, fixed shifts/rotates, quick arithmetic, register arithmetic/logical,
MOVEQ, SWAP, EXT). It calculates the width-truncated result, signed overflow,
unsigned carry/borrow, extend preservation and ADDX cumulative zero separately.
It accepts either packed decimal CCR or one of the five flags. Unknown labels,
parity requests, other CPUs, ambiguous operands, unsupported context/parameters,
overflow input and revoked resource admission fall through unchanged. It is not
a whole CPU, arbitrary instruction translation or a cycle-accurate emulator.

## Evidence

Recent local v46 report: validation 0/10 → 0/10, test 0/10 → 0/10;
all ten wrong numeric answers in each split before and after the candidate.
Do not repeat answer-only training. The current checked catalogue was verified
against its existing reference fingerprint and all 12,800 old CCR results
matched the new decomposition. Those are regression data, **not** fresh holdout.

New 384 input cases (four each for 96 non-invariant forms); no overlap within
the scoped projection against the old 12,800-vector catalogue (7,947 distinct
keys). Projection conserves label, width-relevant operands and only relevant
initial flag bits; commutative operands canonicalized. Eight invariant controls
(CLR and MOVEQ, both initial X states) are deliberately not counted as novel.
Fresh cases plus controls run through a newly compiled local Musashi MC68000
harness with verified source digest and PC/D1 invariants. All **392/392**
packed CCRs matched; 2,352 component checks (full word + five bits).
This excludes projected matches with the complete existing v46 source vector
bank, not all other curricula or pretraining; the bit-only questions reuse
the same novel inputs by design, not independent samples. No training
or evaluation data was ingested or archived.

Same real isolated Web HTTP Handler, same request shapes, warmed and paired
alternating routes, 96 full CCR and 96 single-bit questions, balanced JSON/SSE:

| Measurement | Existing route | CCR candidate |
|---|---:|---:|
| Exact responses | 0/192 | 192/192 |
| Simulated fallback | 192 | 0 |
| Total P50 / P95 / P99 (ms) | 1.623 / 1.880 / 17.693 | 2.888 / 3.145 / 16.438 |
| SSE TTFT P50 / P95 / P99 (ms) | 1.522 / 1.714 / 24.741 | 2.785 / 2.980 / 17.230 |

The baseline is a fallback stub, not model inference or model accuracy.
Median/P95 increased at the handler level; there is no claimed service or
model latency gain. Four new unit tests plus 19 previous tests (23/23),
12 HTTP controls including remote rejection, pause and unsupported contexts,
14 existing flag/M68K/ARM64 checks. No change to production, training,
scheduler, model weights, privileges or practice queues. The experiment
obtained the shared XLD lock naturally; remote wall time 67.96 s includes
admission and compilation.

## Reproduce

Place gateway_ccr46.py, test_gateway_ccr46.py and verify_ccr46.py in a fresh
experiment directory under the authorized Windows oracle-fusion folder.
Existing local fusion20-web45-20261221 handler dependencies, reviewed
olie-technical-v21 Musashi source, translate46 metadata/vector evidence,
LLVM compiler and local interpreter required. The verifier uses the
existing pause/priority and XLD lock; it compiles a fresh temporary harness
and freezes its probe exclusively. Existing reference corpus and new probe
remain private. No automatic production activation.

Next: use a distinct fresh numeric CCR probe to compare actual local model-only
versus assisted inference under the same isolated HTTP Handler; separate
model-only learning from deterministic tool precision. The other remediation
requests remain pending; do not repeat or archive this evaluated probe.
