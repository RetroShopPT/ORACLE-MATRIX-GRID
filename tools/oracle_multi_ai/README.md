# ORACLE Multi-AI 1.4 — alpha.4 (experimental)

Experimental opt-in text proposal broker, independent from the production GRID and Adaptive Engine 1.3. No new runtime dependencies; Python 3.10+.

## Available adapters

| Provider | API | Key environment variable | Explicit model variable |
|---|---|---|---|
| OpenAI | Responses | OPENAI_API_KEY | ORACLE_OPENAI_MODEL |
| Meta Muse | Chat Completions | MODEL_API_KEY | ORACLE_META_MODEL |
| Grok | Responses | XAI_API_KEY | ORACLE_GROK_MODEL |
| Claude | Messages | ANTHROPIC_API_KEY | ORACLE_CLAUDE_MODEL |
| Gemini | GenerateContent | GEMINI_API_KEY | ORACLE_GEMINI_MODEL |

Docs: [OpenAI](https://developers.openai.com/api/reference/), [Meta](https://dev.meta.ai/docs/api-reference), [Grok](https://docs.grok.com/developers/rest-api-reference), [Claude](https://platform.claude.com/docs/en/api/messages/create), [Gemini](https://ai.google.dev/api/generate-content).

## Offline first

From this directory:

```sh
python3 -B oracle_multi_ai.py status
python3 -B -m unittest -v
```

Status shows only configuration presence and does not contact any provider. The regression suite uses fabricated responses and dummy credentials, not model inference. This is a separate preview; production services, Raspberry Pi/FPGA nodes, local models, resource reservations and the 1.3 learning database are unchanged.

## Explicit live trial (not run in this release)

Configure the chosen providers' credentials locally through a secret manager, select documented model IDs available on your own account, and configure provider-side spend/rate limits. Never commit keys or paste them into chat. Only use text you have personally reviewed and are authorized to share externally.

```sh
printf '%s' 'Synthetic exercise: how would you test addition in a toy 8-bit CPU?' |
  python3 -B oracle_multi_ai.py compare --providers meta grok --allow-cloud --reviewed-public --max-calls 2 --max-tokens 256
```

No default model, account, network call, or spend. The two consent flags are necessary, but are NOT a secret scanner or a monetary cap. Per run: 4096 UTF-8 input bytes, up to 5 explicitly selected calls, default 2; 512 output tokens maximum per call; at most two concurrent requests; no automatic retries. Requests use fixed official API hosts and do not follow redirects or use proxy environment settings. The 30-second socket timeout is not a guaranteed wall-clock deadline. Each vendor's data handling, availability, token billing and model-specific response behavior must be independently assessed before live use.

The program prints proposals separately with provider/model, elapsed time, SHA-256, reported usage where available, and failure category. Identical responses are not proof of truth. No provider receives another provider's reply; no model gets tools or shell access. No external response is executed or promoted to learning memory. No automatic logging of prompts or answers; console output includes answers and should be handled as review material. The secret-pattern check is only a heuristic; private source, user data, credentials, invoices and proprietary assets must remain local.

## Original alpha.1 integration roadmap (historical)

1. **OLIE and GRID** — a local-only provider interface behind the existing model admission/resource guard; ONNX/MLX/Ollama are runtime options, not interchangeable models. Add independent deterministic verifier and signed review receipts. Only existing approved/shareable 1.3 lessons may synchronize; never merge provider output directly into memory.
2. **Task orchestration** — evaluate [OpenMausBot](https://github.com/milind-soni/OpenMausBot) in a disposable sandbox before considering any integration. Its published README describes recurring schedules, webhooks, run history, provider selection, and concrete plaintext configuration caveats. Inspect license, pinned upstream commit, storage of credentials, auth, update system, deployment and resource impact. No installation or schedule is enabled in this branch.
3. **Example planned workflow** — every Friday 01:00 Europe/Lisbon (cron `0 1 * * 5`): fetch upstream main for an explicitly authorized LLAPI repo; create an isolated candidate worktree; merge upstream only into that candidate, stop on conflict; compile and run independent tests on authorized, idle workers; report commit SHAs, logs and results. Do not write to main, merge a PR, flash FPGA, remove files or deploy automatically. No overlapping runs; bounded execution; manual acceptance for promotion. This is an example, not a live schedule.
4. **Creative Studio** — [SHIFT AI](https://shiftai.club/) offers media generation under one account; its terms describe third-party model processing. Public API not verified. Keep manual handoff and review only; compare existing image/video/audio tools. No subscriptions, uploads or media generation by this module.
5. **MCP** — future narrowly scoped, read-only provider registry and reviewed job API; no general shell or implicit private-repo access. Separate credentials from application state.
6. **Production gate** — validate each live API with synthetic text under an approved spending limit, then qualify under the GRID resource guard and review provider privacy; only then consider private integration or deployment.

## Evidence

14 offline regression tests passed on Linux-01 with synthetic response envelopes and strict ResourceWarning handling. No API credentials/configured model IDs were visible in that process environment. No live calls, real model responses, training, scheduler integration, or deployment were tested.


## Alpha.2 coordinator bridge

When staged beside an existing MATRIX GRID deployment (with its existing guarded local-router service on loopback), run:

```sh
python -B -m unittest -v
python -B coordinator.py status
python -B coordinator.py tick
```

The status bridge reads the existing M2 health file and aggregate queue counts through SQLite read-only mode. It asks only the existing loopback router's health endpoint, checks credential presence (never values), and emits a bounded, replace-in-place local status receipt. Tick honors the existing 25 GiB free-space floor; it never modifies the GRID queue, starts inference, calls an external provider, or changes the learning database. An operator can schedule this bounded tick using an existing task scheduler (non-overlapping, limited runtime, no elevated privileges). An interactive Windows scheduled task requires the user session to remain logged in.

Explicit local test (existing router handles its admission and resource gates):

```sh
printf '%s' 'Synthetic test: 2+2?' | python -B coordinator.py local --allow-local --max-tokens 32
```

The unified hybrid command independently asks the local model and explicitly selected external providers; it preflights all consent, classifications and credentials before contacting any backend. Output is always pending review.

```sh
printf '%s' 'Synthetic test: 2+2?' | python -B coordinator.py hybrid --allow-local --allow-cloud --reviewed-public --providers meta grok --max-calls 2 --max-tokens 64
```

Never send private task contents to a cloud provider. No automatic task promotion, shell execution, Git write or external inference is enabled. OpenMausBot and SHIFT AI remain evaluation/manual handoff only. The existing M2 service continues to allow only its reviewed synthetic probes.

Validation: 23 offline regression tests passed on Windows using the existing Python runtime; real local router readiness and read-only queue aggregation were observed. One bounded real local generation timed out at the client (45 s), so successful inference is not yet demonstrated. A scheduled read-only monitor completed successfully. No live cloud requests or third-party installations were performed.


## Alpha.3 workflow and WebUI preview

- `workflow_bridge.py` provides a separate bounded SQLite evaluation queue. Only status/readiness jobs are automatically executed by the scheduled tick; build plans and synthetic probe plans remain review-only. No production queue writes or shell execution.
- `mcp_server.py` exposes a restricted stdio MCP interface (status, queue, result, reviewed task planning, manual creative brief and routing plan). It is not a network listener or a remote administration interface.
- `route_policy.py` plans local-first routing and future rotation among explicitly approved providers based on remaining quota and usage. Default cloud quotas are zero. Planning does not perform API calls, enforce a monetary cap, or send messages to providers.
- `webui_gateway.py` offers a bearer-authenticated, loopback-only OpenAI-compatible preview on port 18768, with a deterministic GRID status bot and three local router roles. It never falls back to cloud. Local chat is text-only, single-concurrency, bounded to 128 output tokens and 4096 UTF-8 bytes; busy or timed-out requests must not be interpreted as successful inference. This gateway is not a direct interface to external providers.

For Open WebUI, an authorized administrator must add a separate OpenAI-compatible connection using `http://127.0.0.1:18768/v1` on the same host and enter the locally provisioned gateway token directly into the administration interface. Do not copy the token into chat, Git, screenshots, logs or shared storage. Keep the existing connections. Do not expose the gateway to the network. The status bot returns bounded local status information, not LLM-generated text. Model listing and authenticated status completion were verified; requests without a token received HTTP 401. The WebUI admin connection itself is pending.

OpenMausBot v0.1.227 was evaluated with the published upstream image pinned by digest in a disposable, isolated, network-disabled, read-only container, with resource limits and no credentials or host mounts. Health and upstream MCP tool listing responded; a read-only health tool call also succeeded. The internal bot sandbox reported user namespace refusal, so no bot was activated and the evaluation container was stopped. Oracle MCP and OpenMaus MCP were tested separately; cross-host linking remains unconfigured. SHIFT AI remains a manual reviewed creative-brief handoff only, with no external upload or API call.

Validation: 46 offline regression tests passed on Windows; a real read-only Oracle MCP status job and a scheduled tick completed. The Windows evaluation scheduler runs every 30 minutes while its interactive user is logged in; WebUI gateway is a separate non-elevated interactive logon task. An authenticated local status-bot request completed in 164 ms in a single smoke test (not an LLM benchmark). Successful generative local inference remains unconfirmed. No cloud credentials activated, paid calls, production deployment, or changes to the NAS or learning database.


## Alpha.4 Muse Glimmer 1.5 (local text-only)

The opt-in adapter uses the official 30B INT4 Q4_K GGUF checkpoint from Meta (15,686,273,440 bytes, SHA-256 `ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91`, Hugging Face revision `916bf4e6737f6e99751310a7d4c569f21da516aa`). The independent Windows text-generation candidate uses upstream llama.cpp v1.3.0 / b13865, CUDA 12.4. Download the checkpoint and runtime from official repositories, verify hashes before use; model weights and third-party binaries are not included here.

The first candidate is intentionally conservative: 22 GiB available system RAM, 5800 MiB free GPU memory, idle existing engines, existing GRID priority arbitration, 25 GiB free disk, one request, 2K context, four CPU threads, ten GPU-offloaded layers and low reasoning effort. These values are evaluation gates, not a proven optimal hardware configuration. It starts an authenticated loopback-only child for each request and stops only that child afterward. No tool invocation, cloud fallback, shell execution from model output, automated training or production queue dispatch. The existing cooperative priority gate and recovery marker remain authoritative; do not remove a marker automatically. If RAM or GPU admission fails, defer.

The gateway lists `oracle-muse-glimmer-1.5` only after a real synthetic arithmetic smoke passes and the installed file signatures match. A failed/deferred inference is not a successful answer. Initial validation: 53 offline regression tests passed, including fail-closed routing; authenticated candidate HTTP listing and status plus unauthorized rejection passed; the existing evaluation gateway was upgraded with backup and verified to preserve its four previous model IDs. The model download was initiated but the real smoke and full Open WebUI administrative connection remain pending. A bounded local qualification watcher checks the verified download, runtime options, resources and, if admitted, the actual synthetic completion and authenticated gateway. No external inference calls.

Muse Glimmer uses llama.cpp rather than ONNX Runtime for the first evaluation. Existing ONNX capability and learning checks remain independent and unchanged. Official model docs: https://dev.meta.ai/docs/muse-glimmer/deploy and https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF.


## Alpha.5 ONNX retrieval, guarded routing and OpenMaus snapshot

- Reuse the pre-existing local E5 ONNX Runtime CPU model and its fixed 164-reference C++ test corpus; no download or new inference API. The eight existing ranking-parity comparisons passed (8/8). This verifies parity on a fixed corpus, not review of arbitrary answers or all private project data. The search worker verifies the graph and index signatures, uses the existing admission hook, bounds input and output and returns references only. The `oracle-onnx-search` alias is conditional on a local qualification receipt; the receipts, model, indexes and inputs must remain local.
- The independent 20-query intent audit returned 12 correct, 7 abstentions and 1 incorrect. Automatic semantic routing is **not qualified**. `oracle-auto` reports deterministic GRID status on exact single-turn status requests; everything else goes to the existing guarded general local router. No automatic dispatch of actions or fallback to paid models; deferred local responses are not successful inference. Learning candidates remain review-only and existing production M2/database state is not changed.
- Glimmer checkpoint and official CUDA runtime hashes verified. The runtime exposes `llama-fit-params` with `--fit`, `--fit-target`, `--fit-ctx` and `--fit-print`. Actual fit and inference must wait for existing resource admission; do not lower safety floors, assume VRAM capacity, or stop other jobs to qualify. The 22 GiB system-RAM floor was not met during this evaluation. No Glimmer alias until a real completion qualifies.
- `snapshot_export.py` exports a whitelist-only aggregate status. The `openmaus_snapshot_mcp.js` stdio adapter exposes just `oracle_status_snapshot` and `oracle_routine_plan`, with explicit 15-minute freshness and no execution/scheduling, network, shell, or queue mutations. The example configuration is not applied automatically. In the pinned upstream OpenMausBot image, an isolated disposable Node test with only the sanitized snapshot directory mounted read-only and network disabled passed MCP initialize, list, status and fixed routine planning, and rejected an unauthorized shell tool. This was an actual cross-host snapshot transfer, not continuous synchronization or OpenMausBot application registration. User namespace refusal still prevents autonomous agent execution; preserve host protections.
- 60 offline regression tests passed on Windows. The authenticated loopback candidate HTTP smoke passed model listing, HTTP 401 without auth, deterministic status (788 ms), and real ONNX retrieval (6011 ms). After backup and promotion of the experimental gateway, the same smoke passed (106 ms status, 15467 ms search). These are individual observed end-to-end cold-worker timings, not guaranteed service latencies. Existing model IDs and the existing coordinator schedule were preserved. Only the experimental gateway was restarted. The Open WebUI administrative connection remains pending; API compatibility is validated, but the browser chat interface has not been tested end-to-end.
- Zero external inference calls, paid API keys, subscriptions, or production queue submissions. No change to NAS or existing reviewed learning store. The coordinator is centralized; this is not a claim that every GRID node runs the model or the bot.

The ONNX search receipt is a local qualification artifact, not a file to publish. The OpenMaus snapshot includes aggregate state and must also remain local. The generic files and tests only are included in this draft PR.


## Alpha.5 compatibility follow-up (2027-01-02)

- The official npm headless distribution `openmausbot@0.1.225` was evaluated natively on Windows. The 0.1.227 npm version was not published in the registry at test time; the Linux container stays on its separately pinned 0.1.227 release. The npm tarball's SHA-512 registry integrity was checked, packages installed into a dedicated evaluation folder with lifecycle scripts disabled, no global package installation.
- In an isolated local-only OpenMausBot workspace using a separate temporary home and a one-time loopback-only gateway token, health, doctor, listing the Oracle model, creating a temporary text-only status bot and a real status conversation passed. The first chat failed because the upstream client sends a large system context. The gateway now admits bounded text for the deterministic `oracle-grid-status` route only, discards all prompt content for this route, and retains the 4096-byte context limit on all inference routes. Tools and cloud fallback remain forbidden. 61 regressions and the active authenticated gateway smoke passed after backup and experimental gateway restart.
- The native OpenMausBot reports that bot sandboxing is off on Windows. Do not enable general autonomous bots, shell, computer access, or scheduled execution in this configuration. The workspace above was disposable and stopped after the test; no credentials or production agent were deployed. Both Linux hosts continued to refuse unprivileged user namespaces. No AppArmor or sandbox changes.
- The installed Open WebUI 0.14.3 was independently launched into an ephemeral local-only data directory with authentication enabled and a synthetic account, separate from the live service. Model discovery and real `/api/chat/completions` requests passed for the deterministic status, auto-status, and qualified ONNX retrieval (observed request times 822, 192, and 8310 ms respectively). This validates the real Open WebUI backend, not an interactive browser session or the live admin connection. The test stopped only its own child and removed its temporary data.
- The read-only snapshot adapter and portable test were distributed and executed successfully on four reachable Windows/Linux nodes. No heavy model replicas or production services were changed. The snapshot is a point-in-time aggregate with a 15-minute TTL; continuous synchronization is not implied, and unresponsive nodes remain pending. A new copy must be generated and transferred for fresh status. Never publish snapshots.
- The installed llama.cpp `llama-fit-params` returned offline memory projections for layer splits at 1K context without a generation attempt. Example projected GPU/host MiB (model + context + compute): 0 layers 749/15002; 4 layers 1583/13498; 8 layers 2626/12455; 10 layers 3147/11934; 14 layers 4190/10891. These projections are not proof of actual fit; all current production admission thresholds remain in force. Glimmer is downloaded and integrity-verified but real inference is not qualified. The local non-elevated qualification poll rechecks admission every 30 minutes for seven days while the user is logged in, applies a six-hour cooldown after an admitted attempt, and never invokes an external API or lowers the existing safety margins. A failed answer requiring review blocks automatic retry.
- All new test fixtures are local and use synthetic credentials generated on-device. No live database, key, model weights, provider credential, private snapshot, or host identifier is included in this repository. No paid API calls or subscriptions.

Subsequent validation: the fifth reachable desktop node also received the same portable read-only adapter and passed its MCP smoke. In a separate native OpenMausBot fixture, the supported team file dry-run and apply passed on 0.1.225, using a local deterministic status model, `approval: ask`, computer off, browser off, and an engine with tools disabled. The temporary cron routine actually invoked the local gateway and its completed response was observed through the upstream thread history and messages CLI. The test stopped and removed the disposable workspace, and no routine was left running outside the fixture. The version required at least five minutes for its routine timeout and did not accept the newer `continuity` field. The independent wrapper imposed an 80-second wait and stopped the owned fixture. Five reachable desktop nodes were verified; additional FPGA or offline nodes are not asserted to run the adapter. The live Open WebUI service still reported healthy; the authorized live administrator connection remains outstanding. The Glimmer qualification poll was registered and its first actual tick deferred safely because resources were insufficient.


## Alpha.6 — isolated recurring OpenMausBot monitor and private aggregate transfer (2027-01-02)

**Scope:** a persistent read-only monitoring bot, not an unrestricted autonomous agent or a production job dispatcher. The existing evaluation workflow remains separate.

- `oracle_autonomy.js` starts the pinned upstream OpenMausBot 0.1.227 image (`ghcr.io/milind-soni/openmausbot@sha256:5d9d928de60e6ae23e7cb079bc3976484117ba7e6664c7cee8d2c0930ad41213`) as a non-root process in a dedicated rootless Docker container with `--network none --read-only --cap-drop ALL --security-opt no-new-privileges`, bounded CPU, RAM, PIDs and tmpfs. Mount only the sanitized snapshot directory read-only and a dedicated app-state volume; no host filesystem, Docker socket, credentials, other integrations or published ports. The status provider binds container loopback, uses a generated internal token and rejects tool/function requests. It ignores user prompt text entirely and generates a deterministic status summary. Browser and computer are disabled, model tools disabled, approval ask. The upstream internal bot sandbox reports user namespace refusal; only the outer container confinement and restricted deterministic provider are asserted. Do not enable actual tool-using bots under this configuration.
- The upstream health, doctor, model-list, team apply, actual status conversation and history passed. `verify_routine.js` temporarily accelerated the routine and verified a real scheduled completion in the upstream history, then restored the fifteen-minute Europe/Lisbon schedule. A controlled restart exposed intermittent doctor failure; bounded retries and a starting/deferred readiness receipt (never a stale passed receipt) were added. The new controlled restart, routine configuration and actual fresh-status conversation passed, and the restart policy was restored.
- `snapshot_pki.py` creates an independent short-lived mTLS CA and client/server certificates. Private keys remain on their respective hosts in protected local directories. Only public CSRs/certificates need transfer. Use a dedicated CA for this link alone. `snapshot_transfer.py` takes the sanitized `snapshot_export` output and sends it one way from the coordinator via authenticated HTTPS to a particular private tailnet IPv4, bound to that exact interface. The receiver restricts the source IP, requires mutual TLS and pins the client's certificate fingerprint; it admits only one exact POST route and strict schema with zero cloud calls and production dispatch false. It rejects stale/future, repeated/older, oversized or unexpected-field messages, and atomically replaces just the aggregate snapshot. No shell, query endpoint, reverse task channel, messages, credentials, public listener or production queue access. The primary local inference gateway stays on loopback.
- Deployment configuration is intentionally not committed. Configure the protected receiver directory's `transfer.json` with `bind`, `publisher`, `port`, and `snapshot` (absolute path to the dedicated `oracle-autonomy-1.0/oracle-snapshot.json`); configure the publisher's with `host` and `port`. The two addresses must be the explicitly authorized tailnet peers. The client certificate SAN verification uses the receiver's actual private IP. Do not widen binding/firewall rules, grant shell access or expose the service to the Internet. Certificates expire after 90 days; the publisher's recurrence must stop before expiration. Rotate certificates and the pin deliberately; fresh credentials or paid API usage are not automatic.
- Live private link test: successful real aggregate transfer, rejection of replay and unexpected schema field, and TLS failure without client certificate. The Linux user service was enabled; a limited interactive Windows scheduled task publishes every five minutes and was observed actually delivering updated snapshots. The task requires its user session to stay logged in, and is time-bounded to 89 days. Fresh status was consumed through a real upstream OpenMausBot conversation and history. Stale snapshots are explicitly reported rather than silently used. Use the existing scheduler/service controls to stop either end or disable the routine. The only persisted content transferred is the aggregate status; do not commit live state.
- Regression suite: Windows 68 tests, 67 passed and 1 symlink creation test skipped due to platform permissions; Linux transfer suite 7/7 passed, including the symlink test. No external paid inference or subscriptions, new API keys, production dispatch, learning DB modification or public exposure. The qualification policy for Glimmer remains unchanged and current memory admission still defers real generation. The live WebUI admin connection is still pending; the prior isolated backend test remains the verified WebUI result. Do not claim that all external or offline models have been activated.


## ChatGPT plan-backed Codex client (2027-01-02)

The official Codex CLI 0.180.0 has been installed from the pinned `@openai/codex` npm package into a separate per-user evaluation directory (no global installation, lifecycle scripts disabled). The CLI version was verified. Its dedicated `CODEX_HOME` has restricted user/SYSTEM permissions; `codex login status` reports not logged in. Use the official interactive ChatGPT sign-in, never paste tokens into a chat or commit credentials, never configure an API key for this evaluation. No model request has been made. [OpenAI's plan guidance](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan) explains shared included usage and separate API billing.

This is a coding-agent client for explicitly authorized bounded tasks, not an OpenAI-compatible ChatGPT API replacement, not a general WebUI bot or a way to bypass usage limits. The user must authorize sign-in and the live WebUI administrative connection separately. Do not enable recurring Codex work, send private GRID information, purchase additional credits, or allow API fallback. Prefer local status and routine processing; any subsequent coding task must be isolated, bounded, and reviewed. No external API costs were incurred in this setup.


## Plan-backed Codex qualification and GRID status integration (2027-01-02)

- The official pinned Codex 0.180.0 installation was authenticated by the user. `codex login status` returned "Logged in using ChatGPT" without an API key. A single explicitly authorized, synthetic fixed coding task passed using the official `codex exec` interface with read-only sandbox, no approvals escalation, shell tool disabled, web search disabled, hooks disabled, no subagents, no memories, an empty temporary working directory and an allowlisted environment. No private code or GRID data was sent. The result was validated from JSONL events; unexpected tool/item events or incomplete output fail closed. No arbitrary prompt or response is stored in the eligibility receipt. The qualification consumes the user's plan allowance; it is not LAN-local model inference or free unlimited computation. No separate paid API key, purchase, or automatic fallback was enabled.
- `codex_bridge.py` accepts only an explicit one-time `qualify --allow-plan-usage` action with a fixed synthetic task. It will not auto-retry, schedule, or accept user prompts. An existing receipt requires review rather than silently making a second request. `status` reads a small local qualification receipt only; it is evidence of the last tested login, not a live authentication or credit-balance check. A WebUI model-shaped entry named `oracle-codex-task-status` returns the deterministic status, ignores prompt text and cannot dispatch Codex, invoke a tool or read authentication material. It is intentionally not an OpenAI-compatible inference proxy. The coordinator and existing workflow report the qualification; production dispatch and learning promotion remain disabled.
- The private snapshot's optional allowlisted Boolean `codex_qualified` is backward-compatible with older snapshots. The receiver accepts only that additional Boolean, not arbitrary fields; mTLS and all existing protection remain unchanged. Actual transfer, replay/unknown-field/no-client-certificate rejection and consumption by the persistent isolated upstream OpenMausBot passed. Its 15-minute routine was preserved, no network was added to the container, and its controlled restart passed. Portable MCP adapters on four additional accessible desktop nodes passed actual fresh-snapshot reads after a one-time transfer. Only the coordinator-to-monitor link is continuously synchronized; the other portable snapshots expire by TTL. No FPGA/ARM nodes are claimed to run Codex.
- 76 Windows regression tests ran, 75 passed, 1 symlink creation test skipped due to platform permissions. Linux snapshot transfer tests 8/8 passed. Active loopback gateway listed seven models/status roles and the Codex status route passed. The installed Open WebUI backend, with its independent ephemeral user/database and local-only gateway, verified model discovery and all four actual chat routes (Codex status, GRID status, auto-status, ONNX search), observed timings 50, 130, 159 and 10331 ms respectively. The live WebUI administrative connection remains outstanding. Do not equate the status route with a Codex conversational agent or claim the existing live WebUI is connected.
- The official pinned Claude Code 2.1.358 Windows package was installed separately, without running npm lifecycle scripts, and its native binary version and official `auth login --claudeai` support were verified. A dedicated protected configuration directory and subscription-only login launcher were prepared. At the final check the CLI still reported logged out; no plan entitlement or inference is asserted. Do not choose Console/API billing, purchase a subscription, enable excess usage, or submit prompts until account sign-in and eligible plan are independently confirmed. [Claude Code setup](https://code.claude.com/docs/en/setup) documents supported plans. Glimmer is downloaded but real generation still awaits the unchanged resource admission thresholds.
- Keep the existing provider API adapters disabled and all locally generated credentials, snapshots, receipts and actual account information out of this PR. No additional API billing was initiated by these tests; the one subscription-backed Codex task uses the plan allowance.


### Claude Code subscription bridge — validated 2027-01-02

The coordinator supports the official native Claude Code client separately
from the disabled metered API adapters. The local operator confirmed that
included-plan usage is available and that paid usage credits are disabled.
The CLI's reported subscription label is retained as reported; the bridge
does not infer billing settings, quota, or plan upgrades from the label.
No credentials, account identifiers, or prompt transcripts are distributed.

- Windows coordinator: official client authenticated and one real fixed
  synthetic request returned the exact expected marker using the included
  subscription. No API key, fast mode, tools, MCP connectors, project data
  or automatic dispatch. The result is a historical qualification receipt,
  not a current quota or billing assertion.
- Native official client version 2.1.358 verified on Linux-01, Linux-02 and
  Raspberry Pi 4 (ARM64). No copied credentials or independent subscription
  calls on those nodes. The MiSTer's ARM32 HPS is not a supported Claude
  Code host; leave FPGA work on existing guarded GRID workers.
- Active Windows regression: 87 tests run, 86 passed, one skipped due to
  the platform symlink limitation. Authenticated gateway lists eight
  profiles; Claude status request passes and unauthenticated access is
  rejected. Open WebUI isolated backend verified all five targeted
  routes. The main Open WebUI admin connection is **not independently
  verified**. Do not copy tokens or modify the live database.
- Private one-way mTLS snapshot accepts only aggregate booleans
  `claude_installed`, `claude_plan_ready`, `claude_smoke_passed`.
  Live transfer, replay rejection, schema rejection, and unauthenticated
  rejection passed. Linux-01, Linux-02 and SERVER-AP01 portable read-only
  MCP adapters verified with the updated aggregate. Raspberry Pi received
  a point-in-time aggregate (no Node.js/MCP server installed there).
  Mac was offline, distribution pending; static snapshots age out after
  15 minutes. No hardware configuration or auto-dispatch changed.

Operator-only commands (from the installed coordinator directory):

```text
python -B coordinator.py claude check
python -B coordinator.py claude status
python -B coordinator.py claude smoke --confirm-included-plan
```

The smoke is reserved once per dedicated client profile; a failed/aborted
attempt is not retried automatically. Use `review --confirm-included-plan
--reviewed-public` with a brief reviewed public coding question via stdin,
only after verifying the signed-in account and that usage credits are
disabled. Each invocation is manual and isolated, with a bounded input,
exclusive lock, timeout, Haiku, no tools, no fast mode, no automatic
fallback and a review-required result. It cannot certify account billing
configuration programmatically. Never run scheduled, on incoming WebUI
messages or with private/unreviewed material. Stop when entitled use is
unavailable.

WebUI `oracle-claude-task-status` is a deterministic state/readiness
profile, **not an inference endpoint or an OAuth-to-API proxy**. The official
CLI is the execution interface for separately approved public coding tasks.
Zero metered API calls in the validation applies to the disabled API
adapters and automatic status routes; one explicitly approved subscription
CLI smoke was performed.

Follow-up (same date): the Mac became reachable. Official native Claude Code version 2.1.358 (ARM64) was installed and the Mac's point-in-time read-only MCP snapshot adapter passed the updated Claude status test. This does not constitute a separate Claude login on the Mac. The main WebUI administration connection still requires independent confirmation.

Next validation: all four native remote client nodes (Linux-01, Linux-02, Raspberry Pi ARM64 and Mac ARM64) received dedicated user-level Claude Code profiles, login/status launchers and the tested operator-only bridge. Each passed all nine offline bridge tests. The profiles are not authenticated until their owner authorizes the official login individually; no credential transfer, paid API, extra credits or unattended inference was used. The coordinator's authenticated eight-profile gateway and main WebUI health were rechecked; the latter's authenticated model list still requires an administrator session.
