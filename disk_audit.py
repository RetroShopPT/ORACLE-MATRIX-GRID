#!/usr/bin/env python3
"""ORACLE disk maintenance: bounded read-only audit; no deletion functionality."""
import argparse, datetime as dt, json, shutil, subprocess
from pathlib import Path
from orchestrator import ROOT, atomic
from monitor import snapshot

CANDIDATES=(
    ("Xcode DerivedData","Library/Developer/Xcode/DerivedData","rebuildable but may be in active use"),
    ("Homebrew downloads","Library/Caches/Homebrew","re-downloadable; review current package activity"),
    ("npm content cache",".npm/_cacache","re-downloadable; review current npm activity"),
    ("pip cache","Library/Caches/pip","re-downloadable; review current Python activity"),
    ("SwiftPM cache","Library/Caches/org.swift.swiftpm","re-downloadable; review active dependency use"),
    ("User logs","Library/Logs","diagnostics may be needed; retain important evidence"),
)
def inspect(home, label, relative, note, timeout=20):
    home=Path(home).resolve(); p=home/relative
    row={"category":label,"relative":relative,"note":note,"allocated_bytes":None,"state":"review_required"}
    if not p.exists(): return {**row,"state":"absent"}
    if p.is_symlink() or p.resolve()!=p or not p.is_dir():
        return {**row,"state":"excluded_noncanonical"}
    try:
        r=subprocess.run(["/usr/bin/du","-skx",str(p)],capture_output=True,text=True,timeout=timeout,check=True)
        return {**row,"allocated_bytes":int(r.stdout.split()[0])*1024}
    except (OSError,ValueError,IndexError,subprocess.SubprocessError):
        return {**row,"state":"size_unavailable"}
def audit():
    home=Path.home(); h=snapshot()
    # Read cooperative reservations without creating/altering database.
    active=[]; lease_state="unknown"
    path=ROOT/"state/oracle.sqlite3"
    if path.is_file():
        try:
            import sqlite3
            db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)
            try: active=[r[0] for r in db.execute("SELECT repo FROM leases ORDER BY repo")]; lease_state="observed"
            finally: db.close()
        except (OSError,sqlite3.Error): pass
    rows=[inspect(home,*c) for c in CANDIDATES]
    d=shutil.disk_usage(home)
    return {"schema":1,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"mode":"audit_only","free_bytes":d.free,"total_bytes":d.total,"host":h["host"],"build_processes":h["build_processes"],"lease_observation":lease_state,"active_repositories":active,"candidates":rows,"cleanup_authorized":False,"cleanup_executed":False,"protection":"No deletion; source, worktrees, archives, backups, user files, app data, secrets, and cloud-sync folders excluded."}
def report(d):
    gib=1024**3
    lines=["# ORACLE — Disk maintenance audit","",f"Observed: {d['observed_at']}",f"Free disk: {d['free_bytes']/gib:.2f} GiB",f"Active cooperative reservations: {len(d['active_repositories'])} ({d['lease_observation']})","", "| Category | Allocated size | Status |","|---|---:|---|"]
    for row in d["candidates"]:
        n=row["allocated_bytes"]; size=f"{n/gib:.2f} GiB" if n is not None else "Unknown"
        lines.append(f"| {row['category']} | {size} | {row['state']} |")
    lines+=["","Sizes are allocated usage estimates, not guaranteed reclaimable bytes (APFS clones, snapshots and shared files may affect savings).","No files were deleted. Cleanup requires explicit approval, refreshed process/lease checks and a supported tool-specific cleanup plan.",d["protection"],""]
    return "\n".join(lines)
def main(drive=None):
    d=audit(); state=ROOT/"state"; text=report(d)
    atomic(state/"DISK-AUDIT.md",text)
    atomic(state/"disk-audit.json",json.dumps(d,indent=2)+"\n")
    if drive:
        path=Path(drive).expanduser()
        if path.name!="XTREME Development Orchestrator" or not path.is_dir(): raise ValueError("Expected existing dedicated ORACLE Drive directory")
        atomic(path/"DISK-AUDIT.md",text)
    print(text)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--drive",type=Path); a=p.parse_args(); main(a.drive)

