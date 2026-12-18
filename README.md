# ORACLE + MATRIX GRID

## Resource policy — Windows/Linux First, Apple Silicon on Demand (2026-12-18)

The MacBook Pro is a personal portable computer, **not an always-on server or a required coordinator**. Prefer explicitly authorized dedicated Windows/Linux nodes for AI inference, training, general builds and FPGA work; keep Raspberry Pi nodes for low-power coordination, monitoring and light backup services. Prefer the node with the requested model already present rather than downloading a duplicate. The portable Mac is a specialist for Apple SDKs, Swift, MLX, Metal and ARM64, and an explicitly opted-in fallback for other compute.

- Background/guarded compute on macOS requires observed AC power and at least five minutes of observed user inactivity. Unknown power or activity fails closed; existing disk (25 GiB), CPU, swap, memory, process and reservation limits remain in force. Status observations and explicit lightweight local chat keep their separate existing guards. No new services, forced wake, sleep prevention or OS power setting changes.
- New local Mac model weights require a separate conservative 50 GiB reserve; the existing general 25 GiB floor is unchanged. Existing models remain available. No automatic download is initiated.
- The scheduler defers new guarded jobs while the mobile gate is closed and rechecks power/activity during its own automatic and heavy jobs. Existing local training and OLIE admission paths inherit the monitor restriction; direct shell jobs and every third-party process are not controlled. Interrupted scheduler jobs require review; no automatic transfer or duplicate execution.
- `python3 -B matrix_grid.py inventory` exposes the local admission policy. `python3 -B matrix_grid.py plan --workload inference --model MODEL < node-observations.json` ranks explicit node observations. The planner requires fresh (<=120 s), authorized, online, resource-admitted observations and matching workload capabilities; `--capability cuda` can add a runtime requirement. For non-Apple work, Mac fallback is opt-in via `--allow-mobile-fallback`. Raspberry Pi is never selected for heavy work. No network dispatch or automatic model downloads are performed.
- Inventory input is an array of observations with `id, role, platform, authorized, online, resource_ok, observed_at` (Unix seconds), `capabilities` (workload names), and optionally `models, power, idle_seconds, free_gib`. Roles: windows_compute, linux_compute, pi_service, mac_mobile. A candidate is advisory; authenticated admission, leases, privacy and executor checks still apply.



**Local-first intelligence, supervised learning and distributed development.**

ORACLE is an experimental, modular engineering assistant designed around Apple Silicon. OLIE provides guarded local AI and knowledge retrieval; MATRIX GRID is an independent, opt-in distributed compute prototype for authorized macOS, Windows and Linux nodes.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Status: experimental](https://img.shields.io/badge/status-experimental-orange.svg)](ROADMAP.md)

```mermaid
flowchart TD
    UI[ORACLE Studio / Local Chat] --> Core[ORACLE Core]
    Core --> OLIE[OLIE: models, RAG, evaluation]
    Core --> Guard[Resource guard, scheduler, evidence ledger]
    Core --> Grid[MATRIX GRID: opt-in synthetic workers]
    OLIE --> Mac[Apple Silicon / MLX]
    Grid --> Windows[Windows node]
    Grid --> Linux[Linux node]
    Grid --> Mac
```

## Components

| Component | Available source | Current maturity |
| --- | --- | --- |
| ORACLE Core | Project profiles, local inventory, resource gating, leases, scheduler, evidence and 18-engine registry | Experimental, selected unit tests |
| OLIE | Local model inventory, lexical/semantic RAG, offline MLX-LM adapters, supervised training and evaluation recipes | Experimental; model/runtime setup and real evaluations separate |
| MATRIX GRID | Signed offline synthetic protocol, capability audit, TLS/HMAC worker and local coordinator | Experimental; no general remote code execution |
| ORACLE Studio | SwiftUI/AppKit control center sources and guarded builder | Candidate; requires macOS and local build validation |
| ORACLE Studio Chat | Original Studio-style Tk desktop interface using the existing OLIE backend | Experimental; fresh install has no weights or index |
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

The explicit setup creates only private-mode local database files and a worker lock, checks the 25 GiB floor plus setup headroom, and optionally indexes this checkout’s committed documentation. It does not import the private edition, start services or download models. Re-running it preserves existing leases and data. For the graphical chat, use a Python installation with Tk and run `python3 -B tools/local_chat/oracle_chat.py`. Use **Preparar RAG** to initialize or refresh the self index, and **Atualizar** to refresh model/project selectors. The chat does not install a runtime or download weights automatically. For a fresh install, the model and project selectors may be empty until the operator explicitly prepares them. Read [OLIE model admission](tools/olie_local_candidates/README.md) and [Local Chat documentation](tools/local_chat/README.md). Local MLX generation is guarded by memory, disk, process and reservation checks; a blocked request is not a failure of the UI.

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

The macOS Community chat has a graphite, cyan and magenta Studio interface, live resource status, project-scoped RAG and guarded local MLX generation. Install the separate Finder launcher with `python3 -B tools/local_chat/install_launcher.py` from the checkout. See [Local Chat documentation](tools/local_chat/README.md).

Ubuntu desktop candidates: [Ubuntu Studio setup](tools/local_chat/UBUNTU.md). Linux retrieval and audit only; generation and distributed execution remain unvalidated.

### Ubuntu portable kit

Download the verified public bundle from the release. The guided installer supports desktop, server and offline modes, and installs Tailscale via its official installer in online mode. ORACLE Chat Studio has optional bounded CPU-only GGUF generation (experimental, no model bundled); MATRIX GRID Studio provides local hardware and connectivity audit. See [first steps](tools/local_chat/LEIA-ME-PRIMEIRO.md).

### ORACLE Chat Studio native macOS and Ubuntu Setup Studio

Native SwiftUI chat uses an explicitly selected local ORACLE checkout (default: Community), the existing OLIE resource gate and lexical RAG. No local models are copied or downloaded. Build on a Mac with Swift and Python: `python3 -B tools/local_chat/build_native_chat.py`. The app installs separately in ~/Applications; existing apps are preserved. The local runtime path can be supplied with --runtime. No cloud requests or tool execution.

Ubuntu Desktop: install the optional ORACLE Setup Studio .deb from the release (with Ubuntu's package installer or apt), then open the graphical installer. The online wizard opens a terminal for sudo and Tailscale sign-in; completion must be verified there. Ubuntu Server: extract the portable zip and run `bash install-ubuntu.sh --server`. No graphical dependencies required for the CLI server mode. Actual Ubuntu device validation pending.

### Adaptive local general chat (macOS)
The native candidate defaults to Qwen3 0.6B 4-bit (when prepared). It distinguishes small-interactive admission from the original heavy-operation policy. The small path is limited to the approved model, <=512 MiB model files, <=96 output tokens, stable swap below 3 GiB, normal memory pressure and adequate CPU/memory margin; it uses the existing worker lock, checks reservations/build processes, monitors execution and stops only its own child if the resource margin deteriorates. The 25 GiB free disk floor and the original heavy gate are unchanged. Greetings can receive a clearly deterministic local response. No internet retrieval, new models or cloud calls. Small model factual quality is limited.

Native Chat Studio keyboard: Return and keypad Enter submit; Shift+Return inserts a newline; Command+Return remains available. IME composition is delegated to the system and held Return does not repeat submission.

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
