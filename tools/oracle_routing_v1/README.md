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

## Evidence, 20 December 2026

Windows and macOS each passed 12 Python tests and 14 Promptfoo 0.128.0 fixture checks. Each opened a verified copy of the private catalog (35 projects, 6 reviewed facts) and retrieved a pinned project reference. Both HTTP servers served the versioned stylesheet. No physical iPhone test.

Final stricter live checks passed 2/3 on Windows and 3/3 through the Mac bridge. Windows correctly identified undefined behavior but added an unnecessary code block. MiSTer is a deterministic reference case. The two C prompts receive reference context. Mac requests may forward to Windows. These results do not establish independent model quality or native MLX performance. Keep the candidate under review.

Edge fixture at 390 and 1440 CSS pixels showed black background, green body copy and no horizontal document overflow.
