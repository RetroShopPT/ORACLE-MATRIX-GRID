#!/usr/bin/env python3
"""ORÁCULO operational console: project briefing, cooperative leases and evidence."""
import argparse, datetime as dt, json, sqlite3, secrets, subprocess, sys
from pathlib import Path
from orchestrator import ROOT, atomic, repo_key
from monitor import snapshot

STATE=ROOT/"state"
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def load(path): return json.loads(path.read_text())
def project_policy(config, policy, name):
    if name.casefold()=="oracle":
        return {"name":"ORACLE","repo":"RetroShopPT/ORACLE-MATRIX-GRID","profile":"infrastructure","workflow":policy["profiles"]["infrastructure"]}
    matches=[s for s in config["streams"] if s["name"].casefold()==name.casefold()]
    if len(matches)!=1: raise ValueError("Use the exact project name from 'projects'")
    s=matches[0]
    key=policy["stream_profiles"][s["name"]]
    return {**s,"profile":key,"workflow":policy["profiles"][key]}
def connect(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=10)
    db.row_factory=sqlite3.Row
    db.executescript("""CREATE TABLE IF NOT EXISTS leases(repo TEXT PRIMARY KEY COLLATE NOCASE, session TEXT NOT NULL, token TEXT NOT NULL, acquired TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS evidence(id INTEGER PRIMARY KEY, created TEXT NOT NULL, project TEXT NOT NULL, session TEXT NOT NULL, status TEXT NOT NULL, summary TEXT NOT NULL, reference TEXT NOT NULL, attribution TEXT NOT NULL);""")
    return db
def acquire(db,repo,session):
    token=secrets.token_urlsafe(24)
    try:
        with db: db.execute("INSERT INTO leases VALUES(?,?,?,?)",(repo,session,token,now()))
    except sqlite3.IntegrityError: raise ValueError("Repository already reserved; coordinate with its session. No automatic expiry.")
    return token
def release(db,repo,session,token):
    with db:
        cur=db.execute("DELETE FROM leases WHERE repo=? AND session=? AND token=?",(repo,session,token))
        if cur.rowcount!=1: raise ValueError("Reservation not released: credentials do not match")
def record(db,project,session,status,summary,reference):
    if not summary.strip() or not reference.strip() or not session.strip(): raise ValueError("Session, summary and evidence reference required")
    with db: db.execute("INSERT INTO evidence(created,project,session,status,summary,reference,attribution) VALUES(?,?,?,?,?,?,?)",(now(),project,session,status,summary,reference,"session_reported_not_independently_verified"))
def inventory():
    p=STATE/"inventory.json"
    return load(p) if p.is_file() else {"repositories":[],"observed_at":None}
def match_repo(inv,name):
    return next((r for r in inv["repositories"] if r["repo"].casefold()==(name or "").casefold()),None)
def age_minutes(value):
    if not value: return None
    return (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(value)).total_seconds()/60
def checkout_info(config,repo,checkout):
    roots=[Path(x).expanduser().resolve() for x in config["local_roots"]]
    p=Path(checkout).expanduser().resolve(strict=True)
    if not any(p==r or r in p.parents for r in roots): raise ValueError("Checkout outside configured roots")
    def git(*args):
        return subprocess.run(["git","-C",str(p),*args],capture_output=True,text=True,check=True,timeout=8).stdout.strip()
    if Path(git("rev-parse","--show-toplevel")).resolve()!=p: raise ValueError("Select exact checkout root")
    if repo_key(git("config","--get","remote.origin.url"))!=(repo or "").lower(): raise ValueError("Checkout origin does not match project mapping")
    return {"branch":git("rev-parse","--abbrev-ref","HEAD"),"commit":git("rev-parse","HEAD"),"dirty_entries":len(git("status","--porcelain").splitlines()),"agents_md":(p/"AGENTS.md").is_file()}
def brief(conf,policy,inv,project,checkout=None):
    p=project_policy(conf,policy,project)
    repo=match_repo(inv,p["repo"])
    age=age_minutes(inv.get("observed_at"))
    h=snapshot()
    blockers=[]
    if not repo: blockers.append("Repository mapping missing or not in last inventory")
    elif repo["archived"]: blockers.append("Archived repository; confirm authorization")
    if age is None or not 0<=age<=15: blockers.append("Inventory stale; refresh before relying on remote state")
    if not checkout: blockers.append("Exact local checkout/branch not yet confirmed")
    compilation=h["host"].get("compilation_gate",{})
    if compilation.get("status")!="eligible_for_review": blockers.extend(compilation.get("reasons",["Compilation gate unavailable"]))
    live=checkout_info(conf,p["repo"],checkout) if checkout else None
    if live and live["dirty_entries"]: blockers.append("Local changes present; preserve and reconcile before editing")
    return {"generated_at":now(),"project":p,"repo_from_inventory":repo,"inventory_age_minutes":age,"live_checkout":live,"host":h,"blockers":blockers,"required_context":["Read project AGENTS.md","Confirm remote branch/commit via GitHub","Consult Drive technical memory and accessible chats","Check Linear tasks and dependencies","Acquire cooperative repo lease before changes"],"linear_candidates":policy["linear_projects"],"capabilities":policy["capabilities"],"mode":"briefing_only"}
def main():
    if len(sys.argv)>1 and sys.argv[1]=="forge":
        from forge_intelligence import main as forge_main
        forge_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="ops":
        from platform_operations import main as operations_main
        operations_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="platform":
        from oracle_platform import main as platform_main
        platform_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="olie":
        from olie import main as olie_main
        olie_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="readiness":
        from engine_health import main as readiness_main
        readiness_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="matrix-grid":
        from matrix_grid import main as grid_main
        grid_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="target-teacher":
        from target_teacher import main as target_teacher_main
        target_teacher_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="target-synthesis":
        from target_training import main as target_main
        target_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="code-synthesis":
        from code_synthesis import main as synthesis_main
        synthesis_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="teacher":
        from external_teacher import main as teacher_main
        teacher_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx-specialists":
        from mlx_specialists import main as specialist_main
        specialist_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="native-profile":
        from native_profile import main as profile_main
        profile_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="federated-rag":
        from federated_rag import main as rag_main
        rag_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="advanced-route":
        from advanced_router import main as route_main
        route_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="technology-checks":
        from technology_checks import main as tech_main
        tech_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx-technology":
        from mlx_technology import main as tech_main
        tech_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx-programming":
        from mlx_programming import main as programming_main
        programming_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="project-learning":
        from project_learning import main as project_learning_main
        project_learning_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx-model":
        from mlx_model import main as mlx_model_main
        mlx_model_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx-adapters":
        from mlx_adapters import main as mlx_adapters_main
        mlx_adapters_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx-neural":
        from mlx_neural import main as mlx_neural_main
        mlx_neural_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx-lm":
        from mlx_lm_runtime import main as lm_main
        lm_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx-lm-plan":
        from mlx_lm_plan import main as lm_plan_main
        lm_plan_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="mlx":
        from mlx_runtime import main as mlx_main
        mlx_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="neural":
        from neural_engine import main as neural_main
        neural_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="training":
        from training_engine import main as training_main
        training_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="github":
        from github_provenance import main as github_main
        github_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="plugins":
        from plugin_learning import main as plugin_main
        plugin_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="bridge":
        from hybrid_bridge import main as bridge_main
        bridge_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="evolution":
        from self_evolution import main as evolution_main
        evolution_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="learn":
        from learning_engine import main as learning_main
        learning_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="dashboard":
        from control_center import main as dashboard_main
        dashboard_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="coord":
        from coordination import main as coord_main
        coord_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="queue":
        from scheduler import main as queue_main
        queue_main(sys.argv[2:]); return
    if len(sys.argv)>1 and sys.argv[1]=="host":
        from host_engine import main as host_main
        host_main(sys.argv[2:]); return
    conf=load(ROOT/"config.json"); policy=load(ROOT/"protocol.json")
    ap=argparse.ArgumentParser(description=__doc__)
    sp=ap.add_subparsers(dest="cmd",required=True)
    sp.add_parser("projects"); sp.add_parser("status"); sp.add_parser("leases"); sp.add_parser("capabilities")
    maint=sp.add_parser("maintenance"); maint.add_argument("--apply",action="store_true"); maint.add_argument("--drive",type=Path)
    disk=sp.add_parser("disk-audit"); disk.add_argument("--drive",type=Path)
    b=sp.add_parser("brief"); b.add_argument("project"); b.add_argument("--checkout")
    for cmd in ("claim","release"):
        x=sp.add_parser(cmd); x.add_argument("project"); x.add_argument("--session",required=True)
        if cmd=="release": x.add_argument("--token",required=True)
    x=sp.add_parser("record"); x.add_argument("project"); x.add_argument("--session",required=True); x.add_argument("--status",required=True,choices=["validated","implemented_partial","experimental","in_development","planned","blocked"]); x.add_argument("--summary",required=True); x.add_argument("--reference",required=True)
    x=sp.add_parser("report"); x.add_argument("project"); x.add_argument("--limit",type=int,default=20)
    x=sp.add_parser("export"); x.add_argument("--drive",required=True,type=Path)
    a=ap.parse_args()
    inv=inventory()
    if a.cmd=="maintenance":
        from maintenance import main as maintenance_main
        maintenance_main(a.apply,a.drive); return
    if a.cmd=="disk-audit":
        from disk_audit import main as disk_main
        disk_main(a.drive); return
    if a.cmd=="projects": out=[project_policy(conf,policy,s["name"]) for s in conf["streams"]]
    elif a.cmd=="status": out={"name":policy["name"],"release":policy["release"],"protocol":policy["protocol"],"sections":len(policy["sections"]),"profiles":len(policy["profiles"]),"projects":len(conf["streams"]),"repositories":len(inv["repositories"]),"inventory_observed_at":inv.get("observed_at"),"monitor":snapshot()}
    elif a.cmd=="capabilities": out=policy["capabilities"]
    elif a.cmd=="brief": out=brief(conf,policy,inv,a.project,a.checkout)
    elif a.cmd=="export":
        dest=a.drive.expanduser()
        if dest.name!="XTREME Development Orchestrator" or not dest.is_dir(): raise ValueError("Expected existing dedicated Oráculo Drive directory")
        atomic(dest/"ORACULO.md",(ROOT/"ORACULO.md").read_text())
        atomic(dest/"ORACULO-STATUS.md","# ORÁCULO — operational status\n\n"+json.dumps({"time":now(),"release":policy["release"],"sections":len(policy["sections"]),"profiles":len(policy["profiles"]),"projects":len(conf["streams"]),"capabilities":policy["capabilities"],"host":snapshot()["host"]},indent=2)+"\n")
        out={"drive":"written_to_mount; cloud confirmation required"}
    else:
        with connect(STATE/"oracle.sqlite3") as db:
            if a.cmd=="leases": out=[dict(r) for r in db.execute("SELECT repo,session,acquired FROM leases ORDER BY acquired")]
            else:
                p=project_policy(conf,policy,a.project)
                if a.cmd in ("claim","release"):
                    repo=p["repo"]
                    if not repo: raise ValueError("Repository mapping pending")
                    if a.cmd=="claim":
                        if not a.session.strip(): raise ValueError("Nonempty session identifier required")
                        row=match_repo(inv,repo)
                        if not row or row["archived"]: raise ValueError("Repository not eligible: confirm inventory")
                        token=acquire(db,repo,a.session)
                        out={"repo":repo,"session":a.session,"token":token,"scope":"cooperative repo reservation only; no build authorization"}
                    else:
                        release(db,repo,a.session,a.token); out={"released":repo}
                elif a.cmd=="record":
                    record(db,p["name"],a.session,a.status,a.summary,a.reference); out={"recorded":True,"attribution":"session_reported_not_independently_verified"}
                else:
                    if not 1<=a.limit<=100: raise ValueError("limit 1..100")
                    out=[dict(r) for r in db.execute("SELECT * FROM evidence WHERE project=? ORDER BY id DESC LIMIT ?",(p["name"],a.limit))]
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__":
    try: main()
    except (ValueError,OSError,subprocess.SubprocessError,sqlite3.Error) as e:
        print(f"ORÁCULO: {type(e).__name__}: {e}",file=sys.stderr); raise SystemExit(2)

