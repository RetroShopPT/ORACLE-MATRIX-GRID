# MC68000 exact trace route through the Web handler (experimental)

The strict trace44 lookup now has an opt-in adapter for the Windows Morpheus OpenAI-compatible handler. It composes with the previous flag route, admits only the single standalone AUTO user message, supported request fields and token budget >=128, and serves the exact numeric result only if the caller's resource gate returns literal True. Recognition misses bypass the new resource gate and delegate unchanged. Gate failure or pause also delegates to the original route. No production service, identity or model is changed.

21 December 2026 Windows isolation test: imported the actual local Web Handler, bound an ephemeral port on 127.0.0.1 and replaced inference/network functions with a blocked guard and local FALLBACK sentinel. No remote endpoint or production process was called. The 100 generated synthetic inputs (ten per form) were verified with the independent compiled C reference and had zero projected overlaps with both the fingerprint-matched fresh v44 candidate's 100 rows and the earlier trace44 experiment's 100 rows. This is scoped disjointness, not proof about all curricula or pretraining.

| Same HTTP path | Previous experimental handler | New route |
|---|---:|---:|
| Exact reference responses (100 inputs, JSON and SSE) | 0/200 | 200/200 |
| Fallback sentinel calls | 200 | 0 |
| Total P50 / P95 / P99 (ms) | 1.575 / 1.928 / 13.877 | 2.326 / 2.606 / 2.823 |
| Stream TTFT P50 / P95 / P99 (ms) | 1.450 / 1.712 / 12.100 | 2.201 / 2.477 / 15.046 |

The previous path returns a **stub**, not an incorrect model answer. The new path includes real local gate checks; it is slower at median vs the stub, and tails are noisy. No end-to-end speedup or model accuracy gain is inferred. The improvement is verified HTTP coverage without invoking an LM; the candidate remains isolated and unpromoted.

5/5 unit tests, 13 HTTP controls, 10/10 previous flag regressions preserved, 100/100 C cases. The controls include pause, context, model alias, token budget, additional options, augmented strings, bounds, authorization, expert route and tools rejection. The earlier implementation called the gate on unrelated requests; the final implementation checks it only for recognized inputs.

Reproduce in an isolated oracle-fusion child directory on the Windows tree with gateway20.py, fusion20.py, trace_tool.py, trace44.py, reference44.c, verify_trace44.py, these new files, the installed compiler and existing local curriculum. Run `python -B test_gateway_trace44.py`, followed by `python -B verify_web44.py PATH_TO_FRESH_V44_REPORT`. Never bind an externally accessible port; no raw request history or private service configuration is published.

Next: permit independent evaluation through a cooperative bounded worker-admission window; compare real inference only after acquiring the existing shared XLD lock, respecting resource and interaction gates. No model promotion.
