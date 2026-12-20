# OLIE 4.2 — local specialist and C lab

Deploy alongside the installed 4.1 specialist in olie-technical-v21 on WINDOWS-01. Run test42.py with the existing venv, then install42.py once between specialist runs. The installer checks the worker revision, snapshots the existing cycle count and backs up the worker as specialist_worker_v1.py.before42. The first generation starts at shard zero on the next cycle. Preserve the existing banks and reports. To roll back, disable the separate lab task and restore the backup between runs, keeping the complete sequence of reports.

The existing technical scheduler and resource guards control QLoRA. Each 60,000-row bank has 600 batches of 80 training, 10 validation and 10 test prompts. Ten common tasks and eight language/domain variants share the numeric evaluator. Shift and iteration ranges grow over three stages. Splits use different inputs with shared templates, so scores measure in-distribution traces. The bank rotates after 600 slots with a 10,000-generation guard. The worker checks bank fingerprints before resuming experimental adapters. No production promotion.

## Code lab

Run lab42.py with the same Python environment. Register schedule42.ps1 once from the deployed folder for hourly runs under a logged-in Windows user. No cloud model, network dependency or automatic source edits. Requires the pinned local AmigaRecompKit-Faithful-Win native snapshot and GCC path in lab42.py. Changed snapshots require review. The temporary directory separates files but does not sandbox processes. Only trusted sources and fixed C templates with numeric substitutions are compiled.

The lab runs the actual bus/prefetch regression suite, checks eight clock examples from the latest completed v4.2 shard (initial fallback shard zero), generates a faulty cost expression and searches 16 coefficient pairs. It recompiles the unique solution with 64 extra cases. Failures are recorded without changing the project or feeding generated C into QLoRA. This is bounded repair of generated exercises. General source repair and other project builds remain outside this profile.

Inspect curriculum42/code-lab/latest.json, history.jsonl and last-pass.c under olie-specialist-c68k-arm64-v1. The lab respects PAUSE and defers below 2 GiB free. It is CPU-only and separate from the GPU scheduler. Keep reports, project sources, datasets and weights local.
