# Oracle local routing, evaluations and BBS theme

## Scope

This integration uses the Router threshold and ModelPair extracted from [RouteLLM](https://github.com/lm-sys/RouteLLM/tree/0b64fdafe049e596a3f5657c219329f24af24198) with its Apache license. The custom heuristic selects a 256-token quick or 512-token teacher request in the MCP bridge. The existing Fusion service selects the physical model and may enforce lower limits. No trained RouteLLM checkpoint, external embeddings, model downloads, GPU reservation changes or automatic training. The coding/software and analysis/reasoning role selector is evaluated offline only. Direct Open WebUI conversations bypass the MCP adapter.

The teacher includes a narrow ISO C integer arithmetic reminder for relevant technical questions. See [WG14 N1570 §6.5](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf). A stop reason is transport evidence only. Assess semantic accuracy independently.

## Installation

1. From the repository root run `python tools/oracle_routing_v1/stage.py BRIDGE_DIRECTORY`. This creates a fresh oracle_routing_v1 directory and includes the sibling Project Teacher files. Use the existing bridge interpreter.
2. In that directory run `python -m unittest test_bridge test_project_teacher`, then `npm install --no-audit --no-fund` using compatible Node 24 or 26. Set PROMPTFOO_DISABLE_TELEMETRY and PROMPTFOO_DISABLE_UPDATE to 1 and PROMPTFOO_PYTHON to the absolute bridge Python executable.
3. Run `npx --no-install promptfoo eval -c promptfooconfig.json --no-cache --no-write -j 1`. The 14 fixtures use synthetic inputs.
4. Run `python install.py` for the supported v1 bridge. Restore oracle_mcp_v1.py.pre-routing-v1 to roll back after checking for intervening edits. No service restart required.
5. The optional read-only reviewed-v1.sqlite3 is private. Use `/project owner/repo@FULL_SHA query` with an independently verified Git commit. The adapter returns local evidence only. The repository function project_rag.retrieve_snapshot combines a reviewed ledger and scoped lexical results for the same commit when called explicitly. Test from the repository root with `python -m unittest test_olie_evidence tools.oracle_routing_v1.test_project_rag`.
6. The optional live suite uses three fixed public prompts through the installed bridge. Run `npx --no-install promptfoo eval -c live.json --no-cache --no-write -j 1` on a powered host with the gateway online. Do not retry unknown or timed-out calls.

## BBS UI

Open preview.html beside oracle-bbs.css for a static mock-up. check_layout.py uses a temporary Edge profile on Windows. The separate optional theme.py takes the installed Open WebUI package directory. Only the known comfort v4 asset URL is replaced. Run from a private staging directory with the CSS. For rollback restore custom.css and index.html from its comfort-backup directory to static and frontend respectively. WebUI upgrades can overwrite package assets.

## BBS 01 baseline, 20 December 2026

Windows and macOS each passed 12 Python tests and 14 Promptfoo 0.128.0 fixture checks. Each opened a verified copy of the private catalog (35 projects, 6 reviewed facts) and retrieved a pinned project reference. Both HTTP servers served the versioned stylesheet. No physical iPhone test.

The original stricter live checks passed 2/3 on Windows and 3/3 through the Mac bridge. Windows correctly identified undefined behavior but added an unnecessary code block. MiSTer is a deterministic reference case. The two C prompts receive reference context. Mac requests may forward to Windows. These results do not establish independent model quality or native MLX performance. Keep the candidate under review.

Edge fixture at 390 and 1440 CSS pixels showed black background, green body copy and no horizontal document overflow.

## BBS 02 and C reference update

Run `python upgrade_bbs.py OPEN_WEBUI_PACKAGE_DIRECTORY` after BBS 01. The staged script adds two local assets and saves the original index. To roll back, restore frontend/index.html from bbs01-backup after checking for subsequent edits. In the sidebar, FX toggles the moving raster and stars, and CRT toggles a scanline overlay. Reduced motion takes precedence. The two preferences are browser-local. The script does not read messages or send telemetry.

The Edge preview uses a simulated page, including a 320px viewport with a vertical scrollbar. It checks document width against client width, text and background colors, and both switches. Physical Safari and the authenticated UI still need visual confirmation.

The MCP adapter now uses a reviewed ISO C rule for a small subset of ordinary signed int boundary questions in Portuguese and English. It labels the response c-reference and generation_performed=false. This pattern matcher is not a C parser. Other requests still use Fusion. The rule does not run inside Open WebUI's direct model path.

The original live.json checks the old routing contract and intentionally rejects c-reference. Use live-v2.json for the updated deployment. It retains the output checks and expects a reviewed reference for the boundary case. Only overflow tests a generated answer. The MiSTer answer is retrieved. Compare timings with `python report_live.py results.json` after passing `-o results.json` to Promptfoo. Do not commit raw outputs.

A discarded prompt-only trial passed 2/3 on Windows with approximately 100 seconds per C request. The boundary answer omitted undefined behavior. The revised 14 Python tests passed on both hosts, along with the 14 offline Promptfoo checks. A separate INT_MIN subtraction lookup returned the cited reference on both. No claim of improved model weights or independent GPU performance.

| live-v2 case | Windows bridge | Mac bridge |
|---|---:|---:|
| MiSTer reference | 1.345 s | 0.719 s |
| C overflow generation | 30.387 s | 100.729 s |
| C limit reference | 0.928 s | 0.633 s |

All three checks passed on both paths in this single run. The Mac can forward to the Windows coordinator. The generated case remains slow. HTTP checks confirmed both servers returned the BBS 02 CSS and JS bytes.
