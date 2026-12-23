# ORACLE + MATRIX GRID

**Local-first intelligence, supervised learning and distributed development.**

> MATRIX EDITION — an original terminal-inspired identity: near-black surfaces, phosphor-green accents and readable operational status. No film artwork or assets.

ORACLE is an experimental, modular engineering assistant originally designed around Apple Silicon. **NEO** (formerly OLIE) provides guarded local AI, knowledge retrieval, learning and evaluation. **MORPHEUS** names the conversational experience; **NEBU** (Nebuchadnezzar, formerly Oracle Fusion) names the model-integration and coordination layer in the wider project. **MATRIX GRID** is an independent, opt-in distributed compute prototype for authorized macOS, Windows and Linux nodes.

This naming update is presentation-only: the public checkout does not ship every private runtime service, nor does the new identity imply deployed orchestration, improved model quality or a new release. Existing command names, modules, schemas, state directories and bundle identifiers remain compatible.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Status: experimental](https://img.shields.io/badge/status-experimental-orange.svg)](ROADMAP.md)

```mermaid
flowchart TD
    UI[MORPHEUS / ORACLE Studio] --> Core[ORACLE Core]
    Core --> NEO[NEO: models, RAG, evaluation]
    Core -. architectural role .-> NEBU[NEBU: model integration]
    Core --> Guard[Resource guard, scheduler, evidence ledger]
    Core --> Grid[MATRIX GRID: opt-in synthetic workers]
    NEO --> Mac[Apple Silicon / MLX]
    Grid --> Windows[Windows node]
    Grid --> Linux[Linux node]
    Grid --> Mac
```

## Components

| Component | Available source | Current maturity |
| --- | --- | --- |
| ORACLE Core | Project profiles, local inventory, resource gating, leases, scheduler, evidence and 18-engine registry | Experimental, selected unit tests |
| NEO (legacy OLIE) | Local model inventory, lexical/semantic RAG, offline MLX-LM adapters, supervised training and evaluation recipes | Experimental; model/runtime setup and real evaluations separate |
| MATRIX GRID | Signed offline synthetic protocol, capability audit, TLS/HMAC worker and local coordinator | Experimental; no general remote code execution |
| ORACLE Studio | SwiftUI/AppKit control center sources and guarded builder | Candidate; requires macOS and local build validation |
| MORPHEUS / ORACLE Studio Chat | Original terminal-inspired desktop chat, using the existing NEO (OLIE) backend | Experimental; fresh install has no weights or index |
| NEBU (legacy Oracle Fusion) | Wider-project model integration and coordination role | Naming / architecture only in this public checkout; no separate deployment claimed |
| Windows Studio | Python/Tk audit and worker interface, no PowerShell requirement for its Python workflow | Experimental; test on the target machine before use |

The engine registry describes architecture and responsibilities, not 18 production-ready AI systems. No autonomous general-purpose code changes, continuous LLM training, cross-host private project builds, or external provider calls are enabled by default.

## Quick start (macOS)

Install Python 3.10+ and Git from trusted sources. Some optional native functionality requires Xcode Command Line Tools, macOS Apple Intelligence availability, or MLX-compatible Apple Silicon. The public edition is deliberately isolated from any existing installation.

```sh
mkdir -p ~/Developer
git clone https://github.com/RetroShopPT/ORACLE-MATRIX-GRID.git ~/Developer/ORACLE-MATRIX-GRID
cd ~/Developer/ORACLE-MATRIX-GRID
python3 -B community_setup.py doctor
python3 -B community_setup.py init --index-self
python3 -B oracle.py status
python3 -B matrix_grid.py self-test
python3 -B olie.py models
python3 -B tools/local_chat/oracle_chat.py --probe
```

The explicit setup creates only private-mode local database files and a worker lock, checks the 25 GiB floor plus setup headroom, and optionally indexes this checkout’s committed documentation. It does not import the private edition, start services or download models. Re-running it preserves existing leases and data. For the graphical chat, use a Python installation with Tk and run `python3 -B tools/local_chat/oracle_chat.py`. Use **Preparar RAG** to initialize or refresh the self index, and **Atualizar** to refresh model/project selectors. The chat does not install a runtime or download weights automatically. For a fresh install, the model and project selectors may be empty until the operator explicitly prepares them. Read [NEO model admission (legacy OLIE)](tools/olie_local_candidates/README.md) and [Local Chat documentation](tools/local_chat/README.md). Local MLX generation is guarded by memory, disk, process and reservation checks; a blocked request is not a failure of the UI.

After setup, to use the lexical index, explicitly index this checkout or an authorized project with `python3 olie.py index --project ORACLE --checkout "$PWD"` when the resource guard permits. Edit the local configuration only for repositories you are authorized to inspect; do not commit your own project list or secrets.

### MATRIX GRID

Start with `python3 matrix_grid.py inventory` and `python3 matrix_grid.py self-test`. See [worker setup and constraints](tools/matrix_grid_worker/README-PT.md), [Windows Python auditor](tools/matrix_grid_python_audit/README-PT.txt) and [Windows Studio](tools/matrix_grid_windows_studio/README-PT.md).

The network worker only accepts fixed synthetic tasks (hash, bounded C compilation probe, dataset deduplication). It does not accept arbitrary remote shell commands or private source. Enrollment, Tailscale ACLs, individual keys, TLS certificate validation and operator permissions are required. No service is automatically installed or started.

## Privacy and resource protection

- Minimum free-space floor: **25 GiB**. Heavy compute and serial compilation have different conservative gates.
- Public configuration ships empty owner/project/memory mappings. Local state, keys, models, datasets, checkpoints, private history and generated reports are excluded.
- No automatic cloud spend, model downloads, background training or external transmission on startup.
- Secrets stay outside Git; use separate community Keychain identifiers. Review optional network and maintenance operations before authorizing them.
- Model weights, providers, runtime dependencies and third-party software retain their own licenses. MIT applies to the project's original source, not third-party assets.

See [Security](SECURITY.md), [Roadmap](ROADMAP.md), [Contributing](CONTRIBUTING.md) and [the MIT license](LICENSE).

## Tests and development

Community first-run update: **326 automated tests passed** on macOS (210 core + 116 tool tests), with the MATRIX GRID offline self-test, local chat GUI construction and real lexical retrieval from the clean community checkout verified. These are not end-to-end remote node or neural inference validations. See [release evidence](VALIDATION.md).

```sh
python3 -B -m unittest discover -v
(cd tools/local_chat && python3 -B -m unittest -v)
(cd tools/matrix_grid_worker && python3 -B -m unittest -v)
```

Hardware-specific functionality must be validated on the actual target. Do not equate synthetic fixtures, mocked generation, compiled interfaces or a visible Tailscale peer with an operational distributed AI cluster. The public edition retains the resource limits and places background automation behind explicit operator decisions.

## License

MIT — original project source. No private repository history or private project assets are part of this publication.

### Studio Chat Community

<img src="tools/local_chat/assets/oracle-icon.png" width="96" alt="ORACLE Studio Chat icon">

The macOS Community chat has a near-black and phosphor-green Matrix Studio interface, live resource status, project-scoped RAG and guarded local MLX generation. Install the separate Finder launcher with `python3 -B tools/local_chat/install_launcher.py` from the checkout. See [Local Chat documentation](tools/local_chat/README.md).

Ubuntu desktop candidates: [Ubuntu Studio setup](tools/local_chat/UBUNTU.md). Linux retrieval and audit only; generation and distributed execution remain unvalidated.

### Ubuntu portable kit

Download the verified public bundle from the release. The guided installer supports desktop, server and offline modes, and installs Tailscale via its official installer in online mode. ORACLE Chat Studio has optional bounded CPU-only GGUF generation (experimental, no model bundled); MATRIX GRID Studio provides local hardware and connectivity audit. See [first steps](tools/local_chat/LEIA-ME-PRIMEIRO.md).

### ORACLE Chat Studio native macOS and Ubuntu Setup Studio

Native SwiftUI chat uses an explicitly selected local ORACLE checkout (default: Community), the existing NEO (OLIE) resource gate and lexical RAG. No local models are copied or downloaded. Build on a Mac with Swift and Python: `python3 -B tools/local_chat/build_native_chat.py`. The app installs separately in ~/Applications; existing apps are preserved. The local runtime path can be supplied with --runtime. No cloud requests or tool execution.

Ubuntu Desktop: install the optional ORACLE Setup Studio .deb from the release (with Ubuntu's package installer or apt), then open the graphical installer. The online wizard opens a terminal for sudo and Tailscale sign-in; completion must be verified there. Ubuntu Server: extract the portable zip and run `bash install-ubuntu.sh --server`. No graphical dependencies required for the CLI server mode. Actual Ubuntu device validation pending.

### Adaptive local general chat (macOS)
The native candidate defaults to Qwen3 0.6B 4-bit (when prepared). It distinguishes small-interactive admission from the original heavy-operation policy. The small path is limited to the approved model, <=512 MiB model files, <=96 output tokens, stable swap below 3 GiB, normal memory pressure and adequate CPU/memory margin; it uses the existing worker lock, checks reservations/build processes, monitors execution and stops only its own child if the resource margin deteriorates. The 25 GiB free disk floor and the original heavy gate are unchanged. Greetings can receive a clearly deterministic local response. No internet retrieval, new models or cloud calls. Small model factual quality is limited.

Native Chat Studio keyboard: Return and keypad Enter submit; Shift+Return inserts a newline; Command+Return remains available. IME composition is delegated to the system and held Return does not repeat submission.
