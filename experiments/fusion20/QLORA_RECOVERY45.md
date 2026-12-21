# Real NF4 QLoRA checkpoint recovery microbenchmark — 2026-12-21

One hypothesis: a real local QLoRA optimizer trajectory can resume across
processes without replay of committed updates. A new preregistration froze
base file hashes, model revision, source hashes, library versions, GPU/driver
and four deterministic synthetic token batches. No held-out rows, old trial
replay, actual curriculum evaluation, model promotion or production changes.
The existing XLD lock, interactive priority and resource gates were used for
each phase.

| Phase | New updates | Loop time (s) | Checkpoint time (s) |
|---|---:|---:|---:|
| Uninterrupted baseline | 4 | 3.547 | 0 (final terminal snapshot excluded) |
| Interrupt after 2 updates | 2 | 2.640 | 0.749 |
| Resume from checkpoint in new process | 2 | 2.875 | 0.735 |

Baseline admission wait 25.610 s, other phases 0 s. Model load 8.016/8.375/8.125 s
respectively (excluded from loop time). Peak PyTorch allocation 2,024,496,640
bytes in all three phases. Single checkpoint 6,700,860 bytes; retention
kept the latest two (13,401,720 bytes). Four intermediate saves cost
1.484 s (~371 ms/update); the two-phase loops total 5.515 s vs 3.547 s
baseline, without extra model startup or lock wait. Thus checkpointing
is not an unconditional speedup.

Final trainable weights, AdamW state, all four losses, Python RNG, Torch CPU
and CUDA RNG verified **bitwise identical** to uninterrupted baseline.
Two committed updates were not replayed; no test/validation examples used.
Controlled normal process exit, not abrupt crash, power failure or reboot.
No demonstrated accuracy or end-to-end Morpheus latency gain. One tiny
synthetic token workload; full 84-example learning run not yet validated.
Retention deletes only older owned committed checkpoint directories after
verifying new payload; temp staging may remain on errors. Directory metadata
durability on Windows remains unproven.

Three new unit tests (token order, bounded retention, corrupt newest
checkpoint preserves prior state) plus 60 previous tests all passed.
Next: fresh preregistered operation-group curriculum, checkpoint-integrated
validation journal and bounded admission. Validate genuine learning on a new
holdout only after passing validation; test never opened on failed candidate.
No automatic promotion. Preserve practice queue and actual resource limits.
