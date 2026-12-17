# Initial community release validation

2026-12-17 · macOS Apple Silicon · experimental source release

- Core unit tests: 202 passed, 0 failures.
- Tool tests: 116 passed, 0 failures (13 independent tool suites).
- MATRIX GRID offline synthetic self-test: passed.
- Local Chat: GUI construction passed; empty model and index discovery verified in clean checkout.
- Privacy: new Git history, empty local configuration, no private evidence or model files; pattern scan for private identifiers, credential-like values and Drive/Linear URLs: no matches.
- Model inference, new training, multi-machine enrollment and live remote execution were not performed. Windows/Linux physical validation and native Swift release packaging are outstanding.

Tests use synthetic fixtures and mocked external operations. This is not a security certification or general intelligence benchmark.

## Community first-run update — 2026-12-17

- Core tests: 210 passed (including 8 new setup tests); tool tests: 116 passed. Total 326, zero failures.
- Actual first-run initialization: private-mode SQLite databases and worker lock created only in community state. Re-initialization preserves pre-existing lease records in isolated tests.
- Public self-index: 18 committed documents, 80 lexical chunks; no semantic embeddings generated.
- Local Chat: GUI construction passed; real project-scoped lexical evidence recovered without model generation.
- Disk gate: setup and indexing require 25 GiB reserve plus 256 MiB headroom. Unsafe paths and low disk rejected in tests. Retrieval uses read-only SQLite access; metrics are optional.
- No model downloads, background workers, external provider calls, neural generation or shared private state.

## Studio Chat Community — 2026-12-17

- Original Studio-styled Tk interface and original demoscene icon (PNG/ICNS).
- Core tests: 210 passed; tool tests: 116 passed; total 326, zero failures. Existing SQLite ResourceWarning observed.
- GUI construction self-check passed, separate macOS app installed and ad-hoc signature verified; launch process confirmed running. Visual screenshot not verified.
- Approximately 37 GiB free; 25 GiB floor maintained. No models downloaded, neural generation/training, external calls or changes to the private application.

## Ubuntu Studio candidates — 2026-12-17

- Two Linux-specific unit tests passed on Linux x86_64 (temporary Git fixture and mocked disk capacity). Read-only Linux hardware audit executed; no NVIDIA/Tailscale in test environment.
- Nine chat/backend tests passed on macOS, macOS GUI construction rechecked. Ubuntu physical desktop, GPU generation, and node enrollment pending.
- USB installation media found, no writable mounted data volume; no USB modifications.

## Ubuntu complete kit — 2026-12-17

- Core 210 and tool 122 tests passed, including 4 new GGUF adapter tests (mocked generation). Existing SQLite ResourceWarning observed; no test failures. Four GGUF tests also passed on Linux x86_64; Linux audit executed.
- Mac Studio Chat, Linux backend chat and MATRIX GRID Tk construction passed on Mac; physical Ubuntu appearance and real GPU/LLM generation not verified.
- Shell syntax verified; online APT and Tailscale installation, login and distributed enrollment pending actual Ubuntu. Installer supports a verified public Git bundle, no secrets, no code transfer.
- ORACLE private doctor observed 37 GiB free and swap above 2 GiB; no training or heavy model generation attempted.

## Native Chat Studio and Ubuntu Setup Studio — 2026-12-17
- Native ARM64 SwiftUI executable compiled under serial ORACLE guard; ad hoc code signature verified, actual app launched; one macOS 14 onChange deprecation warning. Native backend detected 3 installed models and 3 indexed projects on local configured runtime. Real scoped lexical RAG returned evidence; actual MLX guard deferred generation. No model transfer or external services.
- Ubuntu GUI constructed on macOS Tk; Debian package builder checked with dpkg-deb info/contents/extract on Linux using a synthetic fixture. Actual target Ubuntu graphical package installation, Tailscale login, GPU and neural inference remain unverified.
- Previous full 332 tests passed on v0.1.4-alpha; this cycle validated the new native bridge and wizard specifically. No private runtime path or data in published package.
