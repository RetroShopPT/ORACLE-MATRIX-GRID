"""Community first-run setup: explicit, local-only, bounded; no model downloads."""
import argparse
import json
import os
import shutil
import stat
from contextlib import closing
from pathlib import Path
from orchestrator import ROOT, GIB, MIN_FREE_GIB

def disk_guard(root):
    if min(shutil.disk_usage(root).free, shutil.disk_usage(Path.home()).free) < (MIN_FREE_GIB + 0.25)*GIB:
        raise ValueError("Insufficient free disk for setup (25 GiB reserve + 256 MiB headroom).")

def private_path(path, directory=False):
    """Reject symlinks, special files, other owners, group/world access and hard links."""
    s=path.lstat()
    kind=stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode)
    if not kind or s.st_uid!=os.geteuid() or s.st_mode & 0o077 or (not directory and s.st_nlink!=1):
        raise ValueError("Unsafe existing state entry: "+path.name)
    return path

def directory(path):
    try:path.mkdir(mode=0o700)
    except FileExistsError:pass
    return private_path(path,True)

def file(path):
    try:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        os.close(fd)
    except FileExistsError:pass
    return private_path(path)

def initialize(root=ROOT, index_self=False):
    root=Path(root)
    if root!=root.resolve(strict=True) or not root.is_dir():
        raise ValueError("Use exact canonical checkout root.")
    if not (root/"oracle.py").is_file() or not (root/"config.json").is_file():
        raise ValueError("ORACLE checkout not found.")
    if root!=ROOT:raise ValueError("Setup may only initialize its own checkout.")
    from host_engine import project_checkout
    project_checkout("ORACLE",root)
    disk_guard(root)
    state=directory(root/"state")
    home=directory(state/"olie")
    # Refuse unsafe existing entries before opening databases.
    database=file(state/"oracle.sqlite3")
    memory=file(home/"memory.sqlite3")
    file(state/"worker.lock")
    from oracle import connect as core_connect
    from olie import connect as olie_connect
    for factory,path in ((core_connect,database),(olie_connect,memory)):
        with closing(factory(path)) as db:
            if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise ValueError("Local database integrity check failed.")
    out={"status":"initialized","storage_floor_gib":MIN_FREE_GIB,"network":False,
         "background_services":False,"models_downloaded":False,"index":None}
    if index_self:
        from olie import index_docs
        disk_guard(root)
        out["index"]=index_docs("ORACLE",str(root),"en",False)
    return out

def inspect(root=ROOT):
    state=root/"state"
    if not state.exists():return {"status":"not_initialized","next":"python3 community_setup.py init --index-self"}
    try:
        private_path(state,True);private_path(state/"olie",True)
        private_path(state/"oracle.sqlite3");private_path(state/"olie"/"memory.sqlite3")
        private_path(state/"worker.lock")
    except (OSError,ValueError):return {"status":"incomplete_or_unsafe","next":"Review existing state before setup; nothing was changed."}
    return {"status":"initialized","models_downloaded_by_setup":False,"next":"python3 tools/local_chat/oracle_chat.py"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=["doctor","init"])
    p.add_argument("--index-self",action="store_true")
    a=p.parse_args()
    if a.command=="doctor" and a.index_self:p.error("--index-self requires init")
    try:d=inspect() if a.command=="doctor" else initialize(index_self=a.index_self)
    except (OSError,ValueError,RuntimeError) as e:
        p.exit(2,"Setup blocked: "+str(e)+"\n")
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
