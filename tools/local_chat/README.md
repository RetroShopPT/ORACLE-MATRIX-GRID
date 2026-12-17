# ORACLE Studio — Local Chat (experimental)
A lightweight original Tk desktop front end for the existing ORACLE/OLIE Mac runtime. No additional model, dependency installation, external provider or network service. Session history stays in RAM; no chat transcript, tool execution, automatic model download or cloud fallback. The chat template is included as bounded user-prompt text (not a privileged system role in the current OLIE adapter).

## Use
From a fresh public checkout, run `python3 community_setup.py init --index-self` at the repository root, or select **Preparar RAG** in the chat GUI. This is explicit, offline setup and indexes only this checkout; no weights or runtime are installed. **Atualizar** refreshes selectors without downloading or indexing. It is safe to repeat initialization, but an unsafe or incomplete directory must be reviewed rather than overwritten.

```sh
python3 tools/local_chat/oracle_chat.py
```
Requires Python with Tk, and the public checkout at ~/Developer/ORACLE-MATRIX-GRID. Use **Pesquisa RAG** (project-scoped lexical evidence, labels index commits, no synthesis), or **Chat MLX** (three optional supported model candidates, only when existing guardian and worker lock admit generation; 128 output tokens). No implication that indices are current or candidates have been benchmarked. Follow up with a short question; only a bounded previous turn is used in chat mode. The GUI is a separate candidate, not an update to the stable SwiftUI Studio.

## macOS Studio launcher

Run `python3 -B tools/local_chat/install_launcher.py` from the checkout to install a separately identified, ad-hoc-signed **ORACLE Studio Chat Community.app** in ~/Applications. The installer will not overwrite an existing launcher. The original demoscene-style icon is provided in PNG and ICNS formats. The front end is Tk, not a native SwiftUI rewrite.

## Upstream review, not vendored
- [Nativ](https://github.com/Neywa-Labs/nativ) — MIT repo, native Mac, MLX-VLM, model management, APIs, MCP and local chat. Candidate for optional integration only after dependency, license, privacy, server binding and storage/resource review.
- [MLX Swift Examples](https://github.com/ml-explore/mlx-swift-examples) — MIT, official native chat and LoRA examples; preferred basis for future native SwiftUI rewrite.
- [MLX Swift LM](https://github.com/ml-explore/mlx-swift-lm) — reusable Apple Silicon LLM/VLM library, embeddings, structured generation and fine-tuning.
- [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm) — desktop RAG/agents, compare integration without copying model data.
- [Open WebUI](https://github.com/open-webui/open-webui) — self-hosted web chat; review its current branding/license provisions and security before reuse.
No upstream code copied, cloned, installed or executed in this cycle. Avoid duplicating inference engines and weights; keep all requests behind existing ORACLE gates. Next: native Swift chat view with controlled streaming, project permissions, and independent quality tests; evaluate optional Nativ API on loopback only when permitted.

## Validation
`python3 -B -m unittest -v test_oracle_chat` in this directory (mocked generation). `--probe`, `--rag-test` and `--self-check` exercise live OLIE discovery, retrieval and GUI construction. Inference is admitted only by the live resource guard; no neural generation is claimed for a fresh installation.

## Chat memory candidate 0.1.3 (macOS and Linux)
- Explicit personal profile commands: `memoriza o meu nome como Alice`,
  `memoriza o meu nickname como Pilot`, `qual é o meu nome?`,
  `mostra a minha memória pessoal`, `esquece o meu nome`,
  `apaga a minha memória pessoal`. No model is needed for these operations.
- Only the user's explicit commands persist name/nickname; model responses
  and ordinary conversation are not stored. Data is in a user-only local
  SQLite file outside Git; no cloud sync, no training or exchange between nodes.
- macOS Qwen3 interactive chat uses up to three recent user/assistant turns
  with explicit roles, bounded text and correction-aware instructions.
  This changes prompt context, not neural weights. Coder generation retains
  its original policy and limits. Model accuracy improvement needs independent tests.
- Linux has a separate Personal Memory navigation mode even without GGUF.
  Return sends; Shift+Return adds a line. Resource gates unchanged.
