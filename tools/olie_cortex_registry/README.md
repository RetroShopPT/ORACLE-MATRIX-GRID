# OLIE Cortex Registry 1.0 — evidence-aware local routing
Integrates the three installed MLX models, their pinned download receipts,
current file-size checks, prior offline benchmark summaries, live heavy guard,
and aggregate local learning/RAG counters. It does not re-hash weights or load
models; no automatic promotion, provider transfer, spending or training.
`python3 model_registry.py refresh` exports a credential-free local status
to the existing ORACLE state/olie-cortex-registry.json.
`python3 model_registry.py route --kind code --privacy private` returns an
advisory decision only; exact requests go to deterministic tools.
Unvalidated candidates cannot be selected automatically. Historical baseline
diagnostics are limited and not proof of broad competence. The existing stable
Cortex and engine files are untouched; this is a staged integration.
`python3 -m unittest -v test_model_registry.py`
