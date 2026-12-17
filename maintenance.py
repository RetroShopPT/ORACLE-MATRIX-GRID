#!/usr/bin/env python3
"""ORACLE conservative automatic maintenance. No broad cache purge."""
import argparse, datetime as dt, fcntl, json, os, re, sqlite3, stat, subprocess, time, shutil
from pathlib import Path
from orchestrator import ROOT, atomic
from disk_audit import audit, report as audit_report

# Only regular, stale temporary download fragments, never actual cached dependencies.
TARGETS=(
    ("homebrew_incomplete","Library/Caches/Homebrew/downloads",r"[^/]+\.incomplete"),
    ("npm_temporary",".npm/_cacache/tmp",r"[A-Za-z0-9._-]+"),
)
MIN_AGE=7*86400
MAX_FILES=100
MAX_BYTES=2*1024**3
BUSY=re.compile(r"(swift|xcodebuild|clang|gcc|cc1|cmake|ninja|make|quartus|rustc|cargo|brew|npm|node|pip|python|ruby|git|rsync|curl|wget|ld)(?:[-_.].*)?",re.I)

def scan(home,now=None):
    now=time.time() if now is None else now
    home=Path(home).resolve()
    found=[]
    for category,rel,pattern in TARGETS:
        d=home/rel
        try:
            if not d.is_dir() or d.resolve()!=d: continue
            for entry in os.scandir(d):
                if not re.fullmatch(pattern,entry.name) or entry.name.startswith("."): continue
                try: s=entry.stat(follow_symlinks=False)
                except OSError: continue
                if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_uid!=os.getuid() or now-s.st_mtime<MIN_AGE: continue
                found.append({"category":category,"dir":rel,"name":entry.name,"device":s.st_dev,"inode":s.st_ino,"mtime_ns":s.st_mtime_ns,"size":s.st_size,"allocated":s.st_blocks*512})
        except OSError: continue
    return sorted(found,key=lambda r:(r["mtime_ns"],r["category"],r["name"]))

def process_gate():
    # Ignore only this maintenance process + parent monitor; all other recognized
    # development/package/transfer processes are conservative blockers.
    try:
        p=subprocess.run(["/bin/ps","-axo","pid=,comm="],capture_output=True,text=True,timeout=5,check=True)
        counts={}
        for line in p.stdout.splitlines():
            parts=line.strip().split(None,1)
            if len(parts)!=2: continue
            pid=int(parts[0]); name=Path(parts[1]).name
            if pid in {os.getpid(),os.getppid()}: continue
            if BUSY.fullmatch(name):
                counts[name]=counts.get(name,0)+1
        return counts,True
    except (OSError,ValueError,subprocess.SubprocessError): return {},False

def safe_remove(home,row,now=None):
    now=time.time() if now is None else now
    spec=next((x for x in TARGETS if x[0]==row["category"] and x[1]==row["dir"]),None)
    if not spec or not re.fullmatch(spec[2],row["name"]) or row["name"].startswith("."): return False
    home=Path(home).resolve(); d=home/row["dir"]
    if d.resolve()!=d or not d.is_dir(): return False
    fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        s=os.stat(row["name"],dir_fd=fd,follow_symlinks=False)
        if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_uid!=os.getuid(): return False
        if (s.st_dev,s.st_ino,s.st_mtime_ns,s.st_size)!=(row["device"],row["inode"],row["mtime_ns"],row["size"]): return False
        if now-s.st_mtime<MIN_AGE: return False
        os.unlink(row["name"],dir_fd=fd)
        return True
    except OSError: return False
    finally: os.close(fd)

def execute(home,rows,state,apply=False):
    result={"mode":"automatic_safe" if apply else "preview","candidate_count":len(rows),"candidate_allocated_bytes":sum(x["allocated"] for x in rows),"deleted_files":0,"deleted_allocated_bytes":0,"blocked_reasons":[]}
    if not apply: return result
    if not rows: return result
    lock_path=state/"worker.lock"
    with lock_path.open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            result["blocked_reasons"].append("ORACLE worker active"); return result
        db_path=state/"oracle.sqlite3"
        if not db_path.is_file():
            result["blocked_reasons"].append("Lease database unavailable"); return result
        db=None
        try:
            db=sqlite3.connect(db_path.resolve().as_uri()+"?mode=rw",uri=True,timeout=1)
            # Block new cooperative claims only during the short deletion phase.
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM leases").fetchone()[0]:
                result["blocked_reasons"].append("Active ORACLE project reservation"); return result
            busy,ok=process_gate()
            if not ok or busy:
                result["blocked_reasons"].append("Development/package/transfer processes observed or unavailable"); result["busy_processes"]=busy; return result
            for row in rows:
                if result["deleted_files"]>=MAX_FILES or result["deleted_allocated_bytes"]+row["allocated"]>MAX_BYTES: break
                busy,ok=process_gate()
                if not ok or busy:
                    result["blocked_reasons"].append("New process detected; stopped"); break
                if safe_remove(home,row):
                    result["deleted_files"]+=1; result["deleted_allocated_bytes"]+=row["allocated"]
        except (OSError,sqlite3.Error) as e:
            result["blocked_reasons"].append("Maintenance coordination unavailable: "+type(e).__name__)
        finally:
            if db is not None: db.rollback(); db.close()
    return result

def render(r):
    gib=1024**3
    lines=["# ORACLE — Automatic maintenance", "",f"Observed: {r['observed_at']}",f"Mode: {r['mode']}",f"Disk before: {r['free_before']/gib:.2f} GiB",f"Disk after: {r['free_after']/gib:.2f} GiB",f"Stale eligible temporary files: {r['candidate_count']}",f"Estimated candidate allocation: {r['candidate_allocated_bytes']/gib:.3f} GiB",f"Files removed: {r['deleted_files']}",f"Allocated bytes removed: {r['deleted_allocated_bytes']}", "", "## Protection", "No project sources, worktrees, actual build caches, archives, backups, user files, synced folders or installed dependencies removed.", "Only regular, owned, non-hardlinked stale incomplete Homebrew downloads or npm temporary files are eligible; 7-day age, 100-file/2 GiB maximum. Cooperative reservations and recognizable background processes prevent deletion.", "Disk free changes are observations, not proof of causal savings.", "", "## Blocks", *["- "+x for x in r["blocked_reasons"]], "", "## Disk audit", ""]
    lines.append(audit_report(r["audit"]))
    return "\n".join(lines)

def main(apply=False,drive=None):
    state=ROOT/"state"; state.mkdir(exist_ok=True)
    before=shutil.disk_usage(Path.home()).free
    rows=scan(Path.home()); d=audit()
    r=execute(Path.home(),rows,state,apply)
    # Even no eligible files: expose active reservations, never suggest cache purge.
    if d["lease_observation"]!="observed": r["blocked_reasons"].append("Lease observation unavailable")
    elif d["active_repositories"] and "Active ORACLE project reservation" not in r["blocked_reasons"]: r["blocked_reasons"].append("Active ORACLE project reservation")
    r.update({"schema":1,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"free_before":before,"free_after":shutil.disk_usage(Path.home()).free,"audit":d})
    raw=json.dumps(r,indent=2)+"\n"; text=render(r)
    atomic(state/"maintenance.json",raw); atomic(state/"MAINTENANCE.md",text)
    if drive:
        path=Path(drive).expanduser()
        if path.name!="XTREME Development Orchestrator" or not path.is_dir(): raise ValueError("Expected existing dedicated ORACLE Drive directory")
        atomic(path/"MAINTENANCE.md",text)
    print(text)
    return r

def maybe_daily():
    # Called by existing monitor; no duplicate LaunchAgent or recurring chat.
    state=ROOT/"state"; state.mkdir(exist_ok=True)
    with (state/"maintenance.lock").open("a") as f:
        try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return
        path=state/"maintenance.json"
        if path.exists() and time.time()-path.stat().st_mtime<86400: return
        main(apply=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--apply",action="store_true"); p.add_argument("--drive",type=Path); a=p.parse_args(); main(a.apply,a.drive)

