"""Conservative 18-engine readiness inventory: observed evidence, not certification."""
import argparse, json, datetime as dt
from pathlib import Path
from orchestrator import ROOT, atomic, MIN_FREE_GIB
from scheduler import disk_floor_ok
from monitor import snapshot
from platform_operations import integrity,vault,check_png,regular_read
from training_engine import safe_read
from self_evolution import git
STATE=ROOT/"state"
def inspect(root=ROOT,state=STATE):
    registry=json.loads((root/"platform_registry.json").read_text())
    commit=git(root,"rev-parse","HEAD").decode().strip()
    h=snapshot()
    proof={"current_commit":commit,"report_integrity":integrity(state)["passed"],"vault_permissions":vault(state)["passed"],
           "resource_gate":h["host"]["gate"]["heavy_builds"],"free_gib":h["host"]["free_gib"]}
    previews=[]
    for name in ("studio-overview.png","studio-remote.png","studio-settings.png"):
        try:previews.append({"image":name,**check_png(regular_read(state,name))})
        except (OSError,ValueError):previews.append({"image":name,"status":"unavailable"})
    proof["preview_headers"]=previews
    for name in ("training-status.json","neural-status.json","github-provenance.json"):
        try:
            d=safe_read(state/name)
            proof[name]={"status":d.get("status","recorded"),"commit":d.get("commit",d.get("local_commit")),"current":d.get("commit",d.get("local_commit"))==commit} if d else {"status":"not_observed"}
        except (OSError,ValueError):proof[name]={"status":"invalid"}
    from mlx_runtime import status as mlx_status
    proof["mlx_core"]=mlx_status()
    return {"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"engine_count":len(registry["engines"]),
            "engine_states":{x:sum(e["state"]==x for e in registry["engines"]) for x in ("implemented","integrated","partial")},
            "engines":[{"name":e["name"],"state":e["state"],"entry":e["entry"],"remaining_limit":e["limit"]} for e in registry["engines"]],
            "evidence":proof,"fully_validated":False,"note":"Registry states and selected live read-only evidence. Not an independent product certification or proof of full capabilities."}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--drive",type=Path);a=p.parse_args(argv)
    d=inspect()
    if a.drive:
        dest=a.drive.expanduser()
        if dest.name!="XTREME Development Orchestrator" or not dest.is_dir():raise ValueError("Dedicated Drive folder required")
        if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):raise ValueError("Disk reserve")
        atomic(dest/"ENGINE-READINESS.md","# ORACLE Engine Readiness\n\n"+json.dumps(d,indent=2)+"\n")
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
