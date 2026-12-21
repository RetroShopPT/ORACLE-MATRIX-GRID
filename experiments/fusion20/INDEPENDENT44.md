# Independent v44 adapter evaluation (Windows, 21 December 2026)

Hypothesis: a fresh M68K specialist accepted on its original 10+10 evaluation improves on new, scoped-disjoint exercises. The existing shared XLD lock is acquired at a natural safe point by a bounded nonblocking retry; no training worker is stopped, scheduler changed, priority marker created or production weight replaced. Pause, interactive priority and resource checks precede admission and each generation batch. The local evaluator is isolated, not a new periodic task.

A new seed produced 20 inputs (two per form), all checked against the compiled C reference and projected disjoint from the fingerprint-matched candidate's train/validation/test rows and both earlier trace44 experiments. No evaluation rows were fed to training. This is independence relative to the known fresh adapter's batch, not a guarantee about pretraining or other curricula. Adapter file and report fingerprints remain local to the audit.

The real local base model, Qwen2.5-Coder-1.5B-Instruct NF4, and its fresh accepted LoRA were evaluated with the same tokenizer, prompt, greedy decoding, 16-token limit and batch size 4. A single loaded PEFT model toggled the adapter; paired order alternated per group.

| Independent result | Base | Adapter |
|---|---:|---:|
| Exact and semantic correct | 5/20 | 5/20 |
| Wrong numeric | 15/20 | 15/20 |
| Generation seconds | 9.704 | 10.295 |

No gains or regressions on these 20 rows. The earlier improvement of 3/10 to 4/10 on each original split did not generalize to this small independent set. This is not a broad negative verdict on all model skills. No additional training or promotion.

Actual admission: 44 attempts, 32.375 seconds until shared lock acquired, 8.312 seconds model load, 1,700,274,688 bytes peak allocated CUDA memory. The paired evaluation completed without interruption. Five unit tests passed (bounded timeout, natural release, priority, lock release on gate failure, paired scoring). Timing is indicative local generation only, not interactive gateway latency. A retried or interrupted evaluation does not become a completed training report.

Reproduce in an isolated oracle-fusion child directory on the Windows tree with the existing trace44, verifier, C source, curriculum and guard modules. Run `python -B test_independent_eval44.py`, followed by `python -B independent_eval44.py PATH_TO_FRESH_V44_REPORT --wait 90`. Use the existing local model and compiler only. Do not retry an already evaluated fingerprint just to obtain a better result.

Next: validate the lineage of inherited ARM64 and C candidates before constructing their independent holdouts; record explicit parent adapter hashes in future training reports. For M68K numerical failures, investigate a different learning strategy rather than repeating the same small batches. Keep deterministic exact routing separate from learned-model quality.
