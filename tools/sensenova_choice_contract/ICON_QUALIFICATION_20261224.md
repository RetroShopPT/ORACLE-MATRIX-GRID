# Independent icon matching — 2026-12-24

The previous red-rectangle qualification (3/3, PR #42) did not demonstrate general visual reasoning. This experiment freezes a distinct evaluation-only suite of six synthetic screenshots with a top reference and three bottom tiles, all monochrome. No training, private data, action execution, attribution to a model-weight gain, or production feature activation.

Reproducible generator: `icon_match_qualification.py`; frozen manifest SHA-256 `c0c5d8a09fe681c2b680849220e5e74cf4f6c81a0a29b3f09bf53c387d08edab`. The unique matches cover each position; the other three cases require reporting no unique match (absent or multiple identical icons). The independent pixel baseline reads dark connected row/column bands in fixed layout regions and normalizes scale. It does not derive its response from fixture ID or expected label. It is intentionally specific to this controlled layout, not a general-purpose vision engine. OCR is not meaningful for these text-free icons.

## Actual evaluation

Windows, RTX 4000, SenseNova-Decision-4B Q4_K_M with F16 projector, pinned previously qualified CUDA runner. One isolated leased invocation per case; six distinct cases, no repetitions. Timings begin from prepared RGB/request (native timing includes authorization/inference/return but not fixture generation or input encoding); no claim about user-chat latency. Existing confidence/margin floors 0.20/0.10 preserved. The evaluator's verified-pixel comparison rejects wrong or uncertain candidates; no action executes.

| Case | Expected | Native | Confidence | Margin | Baseline ms | Native ms | Accepted |
|---|---|---|---:|---:|---:|---:|---|
| match-left | left | middle | 0.172914 | 0.022748 | 29.892 | 6523.791 | no |
| match-middle | middle | middle | 0.886386 | 0.843912 | 47.083 | 6390.451 | yes |
| match-right | right | middle | 0.549909 | 0.421837 | 29.257 | 6341.054 | no |
| absent-a | none | middle | 0.593279 | 0.458072 | 43.960 | 6326.157 | no |
| duplicate-a | none | right | 0.421402 | 0.353883 | 30.444 | 6394.743 | no |
| duplicate-b | none | middle | 0.843177 | 0.813291 | 30.105 | 6357.510 | no |

- Deterministic reference 6/6; model-only 1/6 (1/3 positive, 0/3 no-unique-match); gate acceptance 1/6. All six responses passed the structural JSON contract and leases completed. Four wrong responses exceeded both confidence/margin floors, demonstrating that these thresholds alone cannot establish correctness.
- Same-case sample P50: 30.2745 ms vs 6373.9805 ms (~211x slower); nearest-rank P95 47.083 ms vs 6523.791 ms (six samples, not robust tail estimates). Native peak sampled total GPU memory 4449 MiB. No model-only accuracy or latency improvement. Not a broad benchmark.
- Offline 7/7 test groups passed including wrong high-confidence output, missing pattern and deferral. Offline baseline separately 6/6, P50 27.905 ms, P95 nearest-rank 29.246 ms.
- The model stays experimental and disabled. No arbitrary image inputs, scheduler job, services, production routing, training, promotion or merge. This is a rejection of the proposed activation based on available evidence, not a claim that the model fails every other vision task. Advance to OpenFrogNano-4B compatibility and evaluation as the next authorised candidate. Keep the six inputs out of training and preserve the regression witnesses.
