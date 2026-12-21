# Operand overlap: offline evaluation audit

Hypothesis: exact-text deduplication can miss exercises that differ only by irrelevant operand bits.

The read-only auditor checks a v44 M68K report's bank, batch and split fingerprints before reconstructing the reported batch. It then audits the full generation and the existing practice queue against the v42 bank files and v44 generation. The projection preserves the question type and relevant input bits, not just the answer. Unsupported question shapes are counted as unrecognized instead of silently asserting independence.

Run on the Windows checkout with the local specialist modules available:

```powershell
python -B test_operand_overlap.py
python -B operand_overlap.py ROOT ROOT/olie-specialist-c68k-arm64-v1/runs/RUN/report.json
```

Measured on 20 December 2026, generation 10001, 30,000 synthetic exercises (7/7 unit tests, approximately six seconds for the complete CPU audit):

| Source and target | Exact-text baseline | Projected operands |
| --- | ---: | ---: |
| 24,000 train → 3,000 validation | 0 | 1,233 |
| 24,000 train → 3,000 test | 0 | 1,210 |
| 3,000 validation → 3,000 test | 0 | 1,046 |

All 30,000 v44 rows were recognized by the projection. These are potential evaluation overlaps **across the whole generation**, not proof of exposure by any individual adapter. The fingerprint-matched candidate batch of 80 train, 10 validation, 10 test had zero exact and projected overlaps across its own splits; its report indicates no inherited adapter. The audit does not establish independence from base-model pretraining or other curricula. Its small reported improvement (3/10 to 4/10 on each held-out split) is insufficient to promote it.

The two 30-row practice packs had no exact text overlaps against the scanned v42/v44 sources. No projected matches were found in the recognized subset; v42 ARM64 projection coverage is zero and v42 M68K coverage is limited. The packs remain practice-only, unarchived, not fed to training or evaluation. No model or production code changed. Next step: independently evaluated, lineage-aware holdout keys; avoid measuring progress solely on easy saturated single-instruction families. Acquire the shared worker lock before any inference or training evaluation. No model promotion.

