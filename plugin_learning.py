"""Explicit connector handoffs and bounded, session-reported tool learning."""
import argparse, datetime as dt, json, os, re, sqlite3, stat
from contextlib import closing
from pathlib import Path
from orchestrator import ROOT, atomic, MIN_FREE_GIB
from scheduler import disk_floor_ok
STATE=ROOT/"state"
OUTCOMES=("verified_success","failed","blocked","unverified")

def registry():
    return json.loads((ROOT/"plugins.json").read_text())

def connect(path):
    if path.exists() or path.is_symlink():
        m=path.lstat()
        if not stat.S_ISREG(m.st_mode) or m.st_uid!=os.getuid() or m.st_nlink!=1 or m.st_mode&0o077 or m.st_size>2*1024*1024:
            raise ValueError("Unsafe plugin ledger")
    else:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    db=sqlite3.connect(path,timeout=2);db.execute("PRAGMA max_page_count=512")
    db.execute("CREATE TABLE IF NOT EXISTS observations(event TEXT PRIMARY KEY, route TEXT, plugin TEXT, outcome TEXT, elapsed_ms INTEGER, observed TEXT)")
    return db

def record(db,reg,route,plugin,event,outcome,elapsed_ms):
    if route not in reg["routes"] or plugin not in reg["routes"][route]["connectors"]:raise ValueError("Plugin not allowlisted for this route")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",event) or outcome not in OUTCOMES or not 0<=elapsed_ms<=600000:raise ValueError("Invalid metadata")
    with db:
        cur=db.execute("INSERT OR IGNORE INTO observations VALUES(?,?,?,?,?,?)",(event,route,plugin,outcome,elapsed_ms,dt.datetime.now(dt.timezone.utc).isoformat()))
        db.execute("DELETE FROM observations WHERE rowid NOT IN (SELECT rowid FROM observations ORDER BY rowid DESC LIMIT 256)")
    return bool(cur.rowcount)

def summary(db):
    return [{"route":r[0],"plugin":r[1],"samples":r[2],"verified_success":r[3],"failed":r[4],"blocked":r[5],"unverified":r[6]} for r in db.execute("SELECT route,plugin,count(*),sum(outcome='verified_success'),sum(outcome='failed'),sum(outcome='blocked'),sum(outcome='unverified') FROM observations GROUP BY route,plugin ORDER BY route,plugin")]

def plan(reg,rows,route,data_class):
    if route not in reg["routes"] or data_class not in ("private","public","local_only"):raise ValueError("Unknown route/classification")
    spec=reg["routes"][route]; available={x["plugin"] for x in reg["plugins"] if x["advertised_tools"]>0}
    candidates=[p for p in spec["connectors"] if p in available] if data_class=="public" else []
    # Only verified same-route history can change preference. Never promote unverified data.
    evidence={r["plugin"]:r for r in rows if r["route"]==route}
    def score(p):
        r=evidence.get(p,{})
        n=r.get("verified_success",0)+r.get("failed",0)
        return (r.get("verified_success",0)/n if n>=3 else -1)
    ordered=sorted(candidates,key=score,reverse=True)
    return {"route":route,"local_recipe":spec["local"],"connector_candidates":ordered,
            "data_class":data_class,"handoff":"chat review required","auto_execution":False,
            "note":"Session-reported verified observations, not independent proof. Never use private/local-only input with external connector."}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="cmd",required=True)
    s.add_parser("status")
    x=s.add_parser("plan");x.add_argument("route");x.add_argument("--data-class",required=True)
    x=s.add_parser("record")
    for field in ("route","plugin","event","outcome"):x.add_argument("--"+field,required=True)
    x.add_argument("--elapsed-ms",type=int,required=True)
    x=s.add_parser("export");x.add_argument("--drive",required=True,type=Path)
    a=p.parse_args(argv);reg=registry()
    if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):raise ValueError("Disk reserve")
    with closing(connect(STATE/"plugin-learning.sqlite3")) as db:
        if a.cmd=="record":out={"recorded":record(db,reg,a.route,a.plugin,a.event,a.outcome,a.elapsed_ms)}
        elif a.cmd=="plan":out=plan(reg,summary(db),a.route,a.data_class)
        else:
            out={"plugins":len(reg["plugins"]),"advertised_tools":sum(x["advertised_tools"] for x in reg["plugins"]),"routes":len(reg["routes"]),"observations":summary(db),"attribution":"session-reported; no raw requests, results or credentials","direct_local_plugin_execution":False}
            if a.cmd=="export":
                d=a.drive.expanduser()
                if d.name!="XTREME Development Orchestrator" or not d.is_dir():raise ValueError("Dedicated Drive folder required")
                atomic(d/"PLUGIN-LEARNING.md","# ORACLE Plugin Learning\n\n"+json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
