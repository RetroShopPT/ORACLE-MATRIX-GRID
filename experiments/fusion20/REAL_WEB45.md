# ARM64 v45 — real local model versus verified execution (2026-12-21)

One hypothesis: verified numeric execution improves exact results and response
latency versus actual local model-only inference for the ten strict v45
result-only instruction forms. Same actual Web HTTP Handler, same request
shape, paired alternating ordering, same answer scoring and admission.
The isolated base model is Qwen2.5-Coder-1.5B-Instruct NF4, local files only,
greedy, max 16 generated tokens, no adapter, no model downloads or training.
The model fallback is substituted in the isolated handler. This is **not**
the production backend/router, a remote iPhone test, or a model training gain.
Both paths use the same local resource/priority policy, with one warmup each
excluded from timing. Model load measured separately. Ten JSON and ten SSE
requests per route. The Handler buffers model generation before SSE; TTFT is
time to first content event, not time to the first generated token.

## Independent probe and comparison

Twenty fresh questions (two per operation) frozen locally before evaluation;
C11 reference independently agreed on all 20. Excluded known projected
numeric operand keys from all 9,000 numeric v45 catalogue rows (30,000 total),
500 recognized v42 records (20,000 M68K/ARM64 rows in those splits), 60
practice rows, the previous 100 web-probe cases reconstructed and verified
against their saved digest, and 160 numeric rows of two earlier frozen packs
(280 total, all split hashes verified). Those other packs were only used
as an exclusion index; their held-out questions were not sent to inference.
0 known projected collisions; old unrecognized records and base pretraining
remain unknown. No private prompts, datasets, model weights or hashes of local
datasets are published.

| Measurement | Model-only | Assisted |
|---|---:|---:|
| Exact completed numeric answers | 0/20 | 20/20 |
| Non-stop/HTTP failure responses | 1 | 0 |
| Actual model generations | 20 | 0 |
| Total P50 (ms) | 1953.792 | 3.533 |
| Total P95 (ms) | 2068.123 | 24.301 |
| Total P99 (ms) | 2447.442 | 25.393 |
| SSE TTFT P50 (ms) | 1945.279 | 3.521 |
| SSE TTFT P95 (ms) | 2447.183 | 24.019 |
| SSE TTFT P99 (ms) | 2447.183 | 24.019 |

20 gains, zero per-item regressions; ~553x lower median for the supported
numeric probe only. Small sample (20 total, ten SSE); tail percentiles
are descriptive, not a population-wide latency guarantee. Model load
8254.617 ms, peak CUDA allocation 1,198,667,264 bytes and reservation
1,587,544,064 bytes during comparison; neither is whole-system memory.
Remote command wall time 99.23 s including lock wait, preparation and
admission checks. The measured within-request timing excludes between-request
resource checks, not interactive user WAN latency.

Three additional unit tests passed (disjoint reproducibility, strict scoring,
frozen split tamper rejection). The prior experimentally verified route is
unchanged. No service restarted, production configuration/weights changed,
practice archived, model trained, privileges elevated or model promoted.
The experiment obtained the existing XLD lock naturally and checked priority,
GPU and CPU/memory admission. The new result demonstrates the utility of
deterministic execution for this grammar, not generalized reasoning or
learning. Keep the v45 model-learning issue open and do not repeat rejected
answer-only training. Next: apply independently verified decomposition to
M68K CCR (v46) and separately evaluate scoped model learning without
contaminating the test sets.

## Reproduce

Place real_web45.py and test_real_web45.py in a fresh experiment directory
under the authorized Windows oracle-fusion folder. The previously validated
fusion20-web45-20261221 directory and its local evidence, two pre-existing
frozen group45 packs, existing v45 catalogue, C11 compiler, installed
offline NF4 runtime and local v45 report are prerequisites. Run the tests and
then pass a local v45 report path to real_web45.py. The experiment creates
probe.json and result.json exclusively; do not reuse an evaluated probe for
a new candidate. Shared worker lock, resource/priority checks and a bounded
admission wait must pass. No production service receives these questions.

Post-run regression suite on Windows: **19/19** passed (3 existing v45
route tests, 3 evaluator tests and 13 evolution/coordination/remediation tests).
This did not rerun or expose the frozen probe to a model.
