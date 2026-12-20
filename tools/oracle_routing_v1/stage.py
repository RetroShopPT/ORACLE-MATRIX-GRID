"""Stage the runtime next to an existing Oracle MCP bridge without replacing it."""
from pathlib import Path
import shutil
import sys


def main():
    here = Path(__file__).resolve().parent
    target = Path(sys.argv[1]).resolve(strict=True)
    if not (target / "oracle_mcp_v1.py").is_file():
        raise ValueError("Provide the directory containing oracle_mcp_v1.py")
    out = target / here.name
    out.mkdir(mode=0o700, exist_ok=False)
    for name in ("core.py", "routing.py", "bridge.py", "semantic_v4.py", "fetch_external_v4.py", "install.py", "test_bridge.py",
                 "provider.py", "live_provider.py", "live.json", "promptfooconfig.json",
                 "live_v2.py", "live-v2.json", "report_live.py", "c_limits.py",
                 "package.json", "LICENSE-RouteLLM", "copper.py", "copper.css", "fx.css", "oracle-fx.js",
                 "preview.html", "oracle-bbs.css", "theme.py", "upgrade_bbs.py", "check_layout.py"):
        shutil.copyfile(here / name, out / name)
    for name in ("teacher.py", "knowledge.py", "test_project_teacher.py"):
        shutil.copyfile(here.parent / "olie_project_teacher" / name, out / name)
    print(out)


if __name__ == "__main__":
    main()
