#!/usr/bin/env python3
"""Continuous local observations and conservative learning recommendations."""
import argparse, datetime as dt, json, os, sqlite3
from pathlib import Path
from orchestrator import ROOT, atomic
STATE=ROOT/"state"
def connect(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=5); os.chmod(path,0o600); db.row_factory=sqlite3.Row
    db.executescript("""CREATE TABLE IF NOT EXISTS host_samples(bucket INTEGER PRIMARY KEY, ts TEXT, free_gib REAL, load REAL, swap REAL, gate TEXT);
    CREATE TABLE IF NOT EXISTS job_outcomes(id INTEGER PRIMARY KEY, recipe TEXT, status TEXT, elapsed_ms REAL, finished TEXT);""")
    return db
def capture(db,status,completed):
    observed=dt.datetime.fromisoformat(status["observed_at"])
    bucket=int(observed.timestamp())//900; h=status["host"]
    with db:
        db.execute("INSERT OR IGNORE INTO host_samples VALUES(?,?,?,?,?,?)",(bucket,status["observed_at"],h["free_gib"],h["load_1m"],h["swap_used_mib"],h["gate"]["heavy_builds"]))
        for j in completed:
            if not j["started"] or not j["finished"]: continue
            elapsed=(dt.datetime.fromisoformat(j["finished"])-dt.datetime.fromisoformat(j["started"])).total_seconds()*1000
            if elapsed<0: continue
            db.execute("INSERT OR IGNORE INTO job_outcomes VALUES(?,?,?,?,?)",(j["id"],j["kind"],j["status"],elapsed,j["finished"]))
def summary(db):
    n=db.execute("SELECT COUNT(*) FROM host_samples").fetchone()[0]
    latest=db.execute("SELECT * FROM host_samples ORDER BY bucket DESC LIMIT 1").fetchone()
    first=db.execute("SELECT * FROM host_samples ORDER BY bucket LIMIT 1").fetchone()
    outcomes=[dict(r) for r in db.execute("SELECT recipe,COUNT(*) AS observations,SUM(status='succeeded') AS succeeded,ROUND(AVG(elapsed_ms),1) AS mean_elapsed_ms FROM job_outcomes GROUP BY recipe ORDER BY recipe")]
    advice=[]
    if latest and latest["gate"]=="blocked": advice.append("Prioritize lightweight local recipes; heavy builds remain blocked.")
    if any(r["succeeded"]<r["observations"] for r in outcomes): advice.append("Review failed job logs before retrying or changing recipes.")
    if n<4: advice.append("Collect additional comparable host samples before drawing resource trends.")
    return {"host_observations":n,"latest":dict(latest) if latest else None,"observed_free_gib_change":round(latest["free_gib"]-first["free_gib"],2) if n>=2 else None,"job_outcomes":outcomes,"recommendations":advice,"note":"Observed resource and scheduler outcomes only. No causal inference, model training, self-modification, automated permission escalation or measured ChatGPT token saving."}
def capture_current(drive=None):
    status=json.loads((STATE/"host-status.json").read_text())
    path=STATE/"scheduler.sqlite3"; jobs=[]
    if path.is_file():
        source=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=3); source.row_factory=sqlite3.Row
        try: jobs=[dict(r) for r in source.execute("SELECT id,kind,status,started,finished FROM jobs WHERE status IN ('succeeded','failed')")]
        finally: source.close()
    db=connect(STATE/"continuous-learning.sqlite3")
    try: capture(db,status,jobs); d=summary(db)
    finally: db.close()
    text="# ORACLE — Continuous Learning\n\n"+json.dumps(d,ensure_ascii=False,indent=2)+"\n"
    atomic(STATE/"LEARNING.md",text)
    if drive:
        dest=Path(drive).expanduser()
        if dest.name!="XTREME Development Orchestrator" or not dest.is_dir(): raise ValueError("Dedicated Drive folder required")
        atomic(dest/"LEARNING.md",text)
    return d
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--drive",type=Path); a=p.parse_args(argv); print(json.dumps(capture_current(a.drive),ensure_ascii=False,indent=2))
if __name__=="__main__": main()

