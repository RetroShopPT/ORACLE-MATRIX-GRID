# OLIE experimental checkpoint and recovery — 2026-12-21

Hypothesis: retain completed updates during resource-driven interruption
without changing the subsequent optimizer trajectory. Previous real ARM64
trial stopped after 24/42 updates and had no recoverable adapter. Do not replay
that trial; its holdout remains closed.

## Method and evidence (WINDOWS-01)

CPU only, one Torch thread, fixed-seed synthetic frozen 8×8 base with rank-4
trainable matrices, stochastic dropout and AdamW. No real LLM, private data,
GPU or holdout evaluation. Each mode invoked in a separate Python process;
the interrupted mode ended normally after update 24. Resume restored weights,
optimizer, Python/Torch RNG and cursor before updates 25–42.

| Mode | Optimizer updates | Wall seconds (training/checkpoint loop) |
|---|---:|---:|
| Uninterrupted without checkpoint | 42 | 0.1511 |
| Uninterrupted with checkpoint each update | 42 | 3.9022 |
| First process, checkpoint each update | 24 | 2.2194 |
| Second process, restore and finish | 18 | 1.7001 |

Both checkpoint trajectories are **bitwise identical** to baseline for model
and optimizer tensors, all losses and next Python/Torch random outputs.
24 previously committed updates were not replayed. 42 checkpoints occupy
577,177 bytes in this tiny experiment. Incremental wall cost was about 89 ms
per update in this run; not an LLM throughput measurement. Startup/import
time excluded. Checkpointing slows an uninterrupted synthetic run; benefit
depends on interruption frequency and actual adapter size.

Eight new tests and existing 52/52 regressions passed. Tested interrupted
staging, wrong identity, wrong optimizer order, wrong update budget,
incomplete/corrupt latest committed state (no silent fallback) and duplicate
commit. Atomic same-volume directory rename, file flush/fsync, size and
SHA-256 verification; private trusted directory and exclusive caller lock
required. Checksums are integrity checks, not signatures. Windows directory
metadata crash durability is not established by this test; no actual power
loss, Windows reboot, CUDA resume or QLoRA checkpoint performance measured.
GPU RNG code is provisionally implemented but untested. A crash before
checkpoint commit can replay the uncommitted update. No auto-delete,
promotion, production changes, scheduler changes or private data published.

## Next gate

Integrate in a **new preregistered isolated** QLoRA trial, with exact base,
manifest, protocol, environment, training order and validation baseline
identities; enforce exclusive XLD lock, existing pauses/resource checks and
write budget; validate checkpoint overhead/space, exact resumed optimizer
trajectory and bounded retention. Preserve test access journal and do not
open test until candidate validation passes; never reopen prior stopped trial
or promote automatically. Measure actual end-to-end recovery and time saved.
