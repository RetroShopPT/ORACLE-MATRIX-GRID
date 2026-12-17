"""Explicit one-time cache reclamation; never touches project sources or app data."""
import argparse, datetime as dt, fcntl, json, os, re, shutil, sqlite3, subprocess, time
from pathlib import Path
from orchestrator import ROOT, atomic, GIB
from olie import guardian
CACHE=Path.home()/"Library/Caches"
STATE=ROOT/"state";MAX=6*GIB
SPECS=("Codex/Default/Cache","Codex/Default/Code Cache","Codex/Default/Partitions/codex-browser-app/Cache","Codex/Default/Partitions/codex-browser-app/Code Cache","Google/Chrome/Default/Cache","Google/Chrome/Default/Code Cache")
def paths(base=CACHE,now=None):
    now=time.time() if now is None else now
    p=base/"Sparkle_generate_appcast"
    if p.is_dir() and p.resolve()==p:
        for x in sorted(p.iterdir()):
            if x.is_dir() and not x.is_symlink() and re.fullmatch(r"[a-f0-9]{64}",x.name) and now-x.stat().st_mtime>=86400:
                # Only extracted app bundles, never arbitrary content.
                children=list(x.iterdir())
                if children and all(y.name.endswith(".app") and y.is_dir() and not y.is_symlink() for y in children):yield x,"sparkle"
    for rel in SPECS:
        x=base/rel
        if x.is_dir() and x.resolve()==x:yield x,"codex" if rel.startswith("Codex/") else "chrome"
    p=base/"Firefox/Profiles"
    if p.is_dir() and p.resolve()==p:
        for profile in p.iterdir():
            x=profile/"cache2"
            if x.is_dir() and x.resolve()==x:yield x,"firefox"
def scan(base=CACHE):
    out=[]
    for p,category in paths(base):
        if p.resolve()!=p or not p.is_relative_to(base):continue
        s=p.stat()
        if s.st_uid!=os.getuid():continue
        r=subprocess.run(["/usr/bin/du","-skx",str(p)],capture_output=True,text=True,timeout=20,check=True)
        out.append({"path":str(p.relative_to(base)),"category":category,"bytes":int(r.stdout.split()[0])*1024,"device":s.st_dev,"inode":s.st_ino,"mtime_ns":s.st_mtime_ns})
    return out
def process_check():
    r=subprocess.run(["/bin/ps","-axo","comm="],capture_output=True,text=True,timeout=5,check=True)
    names=r.stdout.lower()
    return {k: any(re.search(p,line) for line in names.splitlines()) for k,p in {"sparkle":r"generate_appcast|/binarydelta|/sparkle/","codex":r"[/ ]codex(?:\.app|$| helper)","chrome":r"google chrome","firefox":r"[/ ]firefox(?:\.app|$)"}.items()}
def open_paths():
    r=subprocess.run(["/usr/sbin/lsof","-nP","-u",str(os.getuid()),"-Fn"],capture_output=True,text=True,timeout=30)
    if r.returncode not in (0,1) or not r.stdout:raise ValueError("Cannot observe open files")
    return [line[1:] for line in r.stdout.splitlines() if line.startswith("n/")]
def same(p,row):
    if p.is_symlink() or p.resolve()!=p or not p.is_dir():return False
    s=p.stat();return (s.st_dev,s.st_ino,s.st_mtime_ns,s.st_uid)==(row["device"],row["inode"],row["mtime_ns"],os.getuid())
def run(apply=False,target_gib=5):
    rows=scan(); before=shutil.disk_usage(CACHE).free
    result={"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"before_bytes":before,"target_bytes":int(target_gib*GIB),"candidates":len(rows),"candidate_bytes":sum(x["bytes"] for x in rows),"deleted":[],"skipped":[]}
    if not apply:return result
    if not shutil.rmtree.avoids_symlink_attacks:raise ValueError("Safe rmtree unavailable")
    with (STATE/"worker.lock").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        g=guardian(False)
        if not g["allowed"]:return {**result,"blocked":g["reasons"]}
        with sqlite3.connect(STATE/"oracle.sqlite3",timeout=1) as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM leases").fetchone()[0]:raise ValueError("Active lease")
            opened=open_paths()
            allocated=0
            for row in sorted(rows,key=lambda x:(x["category"]!="sparkle",-x["bytes"])):
                if shutil.disk_usage(CACHE).free-before>=target_gib*GIB or allocated+row["bytes"]>MAX:break
                p=CACHE/row["path"]
                if process_check()[row["category"]] or any(x==str(p) or x.startswith(str(p)+"/") for x in opened) or not same(p,row):
                    result["skipped"].append({"category":row["category"],"reason":"active or changed"});continue
                shutil.rmtree(p)
                allocated+=row["bytes"]
                result["deleted"].append({"category":row["category"],"allocated_bytes":row["bytes"]})
            db.rollback()
    result["after_bytes"]=shutil.disk_usage(CACHE).free;result["observed_gain_bytes"]=result["after_bytes"]-before
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--apply",action="store_true");p.add_argument("--drive",type=Path);a=p.parse_args()
    d=run(a.apply)
    if a.apply:
        atomic(STATE/"cache-reclaim.json",json.dumps(d,indent=2)+"\n")
        if a.drive:
            x=a.drive.expanduser()
            if x.name!="XTREME Development Orchestrator" or not x.is_dir():raise ValueError("Dedicated Drive folder required")
            atomic(x/"CACHE-RECLAIM.md","# ORACLE cache reclamation\n\n"+json.dumps(d,indent=2)+"\n")
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
