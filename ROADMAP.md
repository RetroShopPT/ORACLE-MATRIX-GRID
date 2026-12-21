# Roadmap

## MORPHEUS 2.0 — development name

MORPHEUS 2.0 replaces the working name Morpheus Turbo. This is a roadmap designation, not a release or production model switch. Require measured same-path latency and accuracy improvements before a stable 2.0 release. OLIE 6.0 is a development milestone, subject to demonstrated learning and regression gates.

## ORACLE FUSION 2.0 acceptance plan

**Candidate under evaluation.** The current milestone covers a local batch
adapter. Stable promotion requires evidence for the complete service path.

- [x] [Local batch experiment](experiments/fusion20/) with explicit admission,
  exact deduplication, bounded concurrency, failure isolation and preserved order.
  Windows synthetic result: 32 individual lookups versus 4 batched, 32 identical
  rows including eight unresolved inputs. Six unit tests passed.
- [x] Local repeated, mixed and unique workload comparisons; 96/96 rows preserved with the staged division-by-zero reference. No service activation.
- [ ] **Morpheus** — integrate behind an opt-in switch. Test mixed and unique
  workloads, streaming, policy isolation and 503 recovery. Record TTFT, total
  P50/P95/P99, errors, memory and accuracy on the same gateway and iPhone.
  Recheck [division reference](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/18) and [Web gateway](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/19)
  after normal startup. Keep rollback available.
- [ ] **MATRIX GRID** — authenticate nodes, prefer Windows, respect Mac battery
  and resource gates. Compare serial and parallel independent tasks, simulate
  stale heartbeats and verify one completion per lease before enabling peers.
- [ ] **OLIE and Code Lab** — diagnose the disabled C68K ARM64 schedule before
  reactivation. Validate CCR against Musashi and Moira, compile translations
  and evaluate unseen cases separately from training exercises.
- [ ] **Memory and Research Lab** — track provenance, licences, deduplication
  and deletion. Benchmark hybrid retrieval, routing and local adapters against
  frozen holdouts. Reject accuracy regressions and unverified teaching examples.
- [ ] **Operations and dashboard** — prove pause, checkpoint recovery and
  non-overlap across normal restarts. Record daily audit evidence at 09:00
  Europe/Lisbon. Show measured data only. Require reviewed rollback and
  explicit approval before stable release or model replacement.

## Platform milestones

All milestones require reproducible evidence; no proposed feature is guaranteed implemented.

- **Foundation:** isolated configuration, tested project registry, resource gates, leases and evidence; public release reproducibility.
- **Intelligence:** native chat, local model discovery, streaming and bounded retrieval; evaluation on held-out technical benchmarks.
- **Learning:** reproducible supervised training, LoRA/QLoRA, licensed datasets, independent regressions and reversible promotion.
- **MATRIX GRID:** authenticated node enrollment, live cross-platform synthetic trials, recovery and health checks, then explicitly authorized workloads.
- **Studio:** native macOS interface and Windows audit/worker UX; accessibility, packaging and cross-platform usability.
- **Advanced:** adapter ecosystem, model routing, local semantic search, supervised evolution and validated distributed compute.

Do not claim production readiness, autonomous training or remote private-code dispatch until acceptance criteria are met.

### Five-minute evolution coordinator
- [x] Existing local scheduler migrated PT10M → PT5M; 300-second slots, legacy audit compatibility, 4/4 coordinator tests and 6/6 evolution-lab tests. Existing worker protections unchanged; observe natural scheduled execution and retain hourly supervision and daily audit.
- [ ] Observe subsequent scheduled cycles, logon/restart behavior, deferrals and interactive latency; evaluate independent holdouts with adapter lineage before any promotion.
- [ ] Extend validated task selection to diverse programming/ARM64 experiments; add measurable quality/latency acceptance gates and human-reviewed publication.

- [x] Experimental exact MC68000 v44 lookup on ten strict trace forms: 100/100 previously unresolved synthetic requests, C reference 2,220/2,220, seven unit tests ([evidence and limits](experiments/fusion20/TRACE44.md)).
- [ ] Validate the fresh adapter independently under the shared worker lock and compare the candidate route through the actual Morpheus gateway; no production promotion without review.

- [x] Opt-in MC68000 v44 routing through the actual isolated Windows HTTP Handler, 200/200 exact JSON/SSE answers vs 200 simulated fallbacks, 13 HTTP controls and five unit tests ([evidence and limitations](experiments/fusion20/WEB44.md)).
- [ ] Resolve continuous worker-lock starvation with cooperative bounded admission for independent adapter evaluation; measure actual inference/latency separately from the isolated gateway candidate.

- [x] Bounded safe-point admission and real independent fresh M68K adapter evaluation: 5/20 base, 5/20 adapter, zero gains/regressions; 5/5 admission/scoring tests ([evidence](experiments/fusion20/INDEPENDENT44.md)).
- [x] Record explicit adapter parent/artifact provenance in the experimental specialist worker; 17 legacy candidates remain unknown, 15/15 tests, first real fresh run recorded with no quality gain ([evidence](experiments/fusion20/LINEAGE.md)).
- [x] Observe and audit actual inherited lineage: 10 hash-verified runs, 0 exact overlaps but 56/200 projected evaluation overlaps (ARM64 v45 51/80); all legacy chains incomplete, 30/30 tests ([evidence](experiments/fusion20/ANCESTRAL_OVERLAP.md)).
- [x] Pre-register isolated ARM64 v45 operation-group experiment: same 200 rows, 35/80 projected overlaps to 0/80; 140 unique frozen rows, 4,580 C-reference comparisons, 42/42 tests ([evidence](experiments/fusion20/GROUP45.md)).
- [x] Execute the fresh pre-registered trial under natural shared-lock admission: 24/42 optimizer steps; resource protection stopped the run. Test untouched, candidate not evaluated, 52/52 technical tests ([evidence](experiments/fusion20/TRIAL45.md)).
- [x] CPU-only synthetic adapter checkpoint prototype: 24/42 committed updates recovered across processes, identical weights/optimizer/losses/RNG, 8 new and 52 existing tests; overhead ~89 ms/update in tiny experiment ([evidence and limits](experiments/fusion20/CHECKPOINT45.md)).
- [x] Actual local NF4 QLoRA synthetic recovery microbenchmark: 2+2 steps across processes, all six state checks bitwise identical to 4-step reference; ~371 ms checkpoint/update, two retained checkpoints, 63/63 tests ([evidence and limits](experiments/fusion20/QLORA_RECOVERY45.md)).
- [x] New grouped ARM64 curriculum with resumable QLoRA: 42/42 real steps across three processes, zero known projected overlap, 4,970 C checks, base 3/28 vs candidate 3/28; rejected before test, 68/68 technical tests ([evidence](experiments/fusion20/RESUMABLE_CURRICULUM45.md)).
- [ ] Change approach: diagnose numeric execution failures (0/16) and preregister error-focused decomposition plus deterministic verified tool routing; independently compare model-only versus assisted accuracy and real Morpheus 2.0 gateway latency. Keep M68K CCR/ARM64 priorities, practice queue and held-out separation. No automatic promotion.

- [x] Five-minute coordinator: bounded verified synthetic practice label remediation with backup/rollback and deduplicated weak-scope requests; 13/13 tests, existing packs 60/60 provenance verified, no model or data repair needed in current packs ([evidence](experiments/fusion20/evolution/REMEDIATION.md)).
- [ ] Observe natural remediation cycles and resolve queued weak-scope requests through independently measured experiments; no automatic model promotion or unsafe service repair.
- [x] Natural five-minute remediation observed: three deduplicated weak-scope requests; 60/60 practice labels checked, lock deferrals respected.
- [x] Isolated v45 ARM64 numeric execution route: 200/200 exact JSON/SSE answers vs 200 stub fallbacks, 100 independent C-reference cases, 3 unit tests, 12 prior-route checks and 12 HTTP controls ([evidence and limitations](experiments/fusion20/WEB45.md)). Local median 1.613 → 2.358 ms; not model or service speedup.
- [ ] Resolve remaining v45 model-learning failure and measure real model-only versus assisted latency/accuracy against a separate frozen numeric probe; no promotion. Preserve remaining remediation requests for ARM64 v47 and M68K CCR.
- [x] Actual local NF4 base model versus strict assisted v45 numeric route, same isolated HTTP Handler: 0/20 → 20/20, model generations 20 → 0, total P50 1953.792 → 3.533 ms, 20 new C-verified cases, no known projected overlap with prior indexed numeric cases. No learning or production latency claim ([evidence and limitations](experiments/fusion20/REAL_WEB45.md)).
- [ ] Next: verified M68K CCR v46 decomposition, with separately registered model learning evaluation and production path acceptance still open. Keep v45 practice and model-learning issue open; no answer-only retraining or promotion.
- [x] M68K v46 strict CCR decomposition: 100 instruction forms, 12,800 old CCR checks, 384 novel projected inputs plus eight invariant controls independently checked against compiled Musashi (392/392), 2,352 component checks. Isolated HTTP 192/192 vs stub, 23/23 unit tests, 14 prior route checks, 12 HTTP controls ([evidence and limitations](experiments/fusion20/CCR46.md)). No model or service latency gain claimed.
- [ ] Next: distinct fresh CCR probe comparing actual local model-only versus deterministic assistance, then ARM64/M68K block requests. Keep model learning and production acceptance pending.
