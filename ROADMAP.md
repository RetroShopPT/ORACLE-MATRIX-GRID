# Roadmap

## Mobile-aware architecture — priority update (2026-12-18)

| Milestone | Status / acceptance gate |
| --- | --- |
| Local Mac mobility guard | Implemented candidate: AC/idle fail-closed admission and separate 50 GiB new-weights reserve, existing resource gates preserved; validate battery and foreground transitions on physical hardware |
| Dedicated-first node placement | Implemented advisory planner: explicit roles, freshness, health, compatible runtime/model, no Mac dependency; test rejection and offline fallback |
| Windows/Linux compute and model storage | Next: authenticate node capabilities, prefer existing model cache, validate actual workload execution and per-volume limits |
| Raspberry Pi always-on control | Planned: authorized Pi enrollment, low-power service deployment, durable coordinator/queue independent of the laptop |
| Cross-host recovery | Planned: authenticated leases, idempotency, checkpoint/retry, disconnect/sleep and restart tests; no automatic job migration until verified |
| Apple Silicon specialist | Preserve MLX/Metal/Swift capability; use on demand, validate live power/user activity and release gates |



All milestones require reproducible evidence; no proposed feature is guaranteed implemented.

- **Foundation:** isolated configuration, tested project registry, resource gates, leases and evidence; public release reproducibility.
- **Intelligence:** native chat, local model discovery, streaming and bounded retrieval; evaluation on held-out technical benchmarks.
- **Learning:** reproducible supervised training, LoRA/QLoRA, licensed datasets, independent regressions and reversible promotion.
- **MATRIX GRID:** authenticated node enrollment, live cross-platform synthetic trials, recovery and health checks, then explicitly authorized workloads.
- **Studio:** native macOS interface and Windows audit/worker UX; accessibility, packaging and cross-platform usability.
- **Advanced:** adapter ecosystem, model routing, local semantic search, supervised evolution and validated distributed compute.

Do not claim production readiness, autonomous training or remote private-code dispatch until acceptance criteria are met.

## AI evolution history (18 December 2026)

The Control Center records daily UTC observations from existing local SQLite history: evolution cycles, host samples and successful local jobs. Native Studio charts and HTML meters show measured activity, not an intelligence percentage. Remote queue history and held-out benchmark quality are separate future milestones. Missing history is explicitly unavailable. No additional model weights are required.

## MATRIX GRID M3 automatic dispatch pilot

Persistent automatic assignment of fixed probes using signed heartbeats, enrolled worker roles, capacity gates, idempotent jobs and fenced leases. Windows/Linux are compute priorities, Raspberry Pi is a lightweight service node, Mac is opt-in guarded fallback. See [pilot operations](tools/matrix_grid_worker/AUTO_DISPATCH.md). Physical Pi and cross-host acceptance, private enrollment, supervised service installation and real workload integration remain pending.

## Evidence-based AI progress

Separate daily activity and knowledge from independent baseline/candidate measurements. The dashboard reads a bounded local evolution-observations.json ledger of sanitized Windows observations (not Git); repeated evidence hashes are deduplicated. Cold process latency includes model loading. Non-LLM synthetic tasks are separated from LLM tests. Manual authenticated device collection is not automatic MATRIX GRID telemetry. Next: repeated comparable benchmarks and authenticated cross-node ingestion, with no weight promotion unless independent evaluation improves.

## XLD continuous dedicated-node specialist pilot

Persistent CPU-only carry/borrow synthetic curriculum with gated checkpoints, separate validation/audit, bounded retries and evidence. Windows E: first, Linux supported, no Mac/Pi training. [Deployment and limits](tools/xld_continuous/README.md). No LLM production promotion; real autonomous LLM training and authenticated cross-node telemetry remain acceptance milestones.

## OLIE Technical Learning v2

Five-domain offline QLoRA trace pilot, separate validation/test, fixed tool-backed references and experimental checkpoints only. [Implementation and limits](tools/olie_technical_v2/README.md). Extended code synthesis and blind benchmarks remain future gates.

## OLIE Technical Learning v2.1

6000 synthetic traces across five domain-specific QLoRA adapter pipelines, finite separated partitions, daily resource-gated rotation and independent acceptance. [Deployment and limits](tools/olie_technical_v21/README.md). Production promotion requires fresh blind benchmarks.

## OLIE v2.1 — verified Windows audit (2026-12-18)

Windows service updated with split-fingerprint audit and backup, 7/7 post-deployment tests; Mac audit/metrics 9/9. Reference GCC/Python/Icarus/Yosys fixtures passed, ARM64 cross-assembled only. v2.1 LLM training not yet run (UTC quota), no adapters promoted. Finite heldout samples may repeat; see [evidence and statistical limits](tools/olie_technical_v21/WINDOWS_AUDIT_20261218.md).
