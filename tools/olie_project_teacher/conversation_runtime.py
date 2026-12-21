"""RIC-64 deployment and read-only bridge diagnostics. No network or model calls."""
import argparse
import hashlib
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
if __package__:
    from .conversation import queue, status, inventory, stage, fingerprint
    from .knowledge import load
else:
    from conversation import queue, status, inventory, stage, fingerprint
    from knowledge import load

ROOT = Path(__file__).resolve().parent
DB = ROOT / "reviewed-v1.sqlite3"
TAG = "    # RIC-64 conversation memory (read-only diagnostics)\n"
HOOK = ("    node = platform.node()\n" + TAG +
        '    if question == "/conversation status":\n'
        '        from .conversation_runtime import snapshot\n'
        '        return dict(node=node, model="OLIE", route="conversation-memory",\n'
        '                    status="memory_status", answer=snapshot(), complete=True,\n'
        '                    generation_performed=False)\n')


def existing(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected existing private regular file")
    return path.resolve()


def open_db(path, mode):
    db = sqlite3.connect(existing(path).as_uri()+"?mode="+mode, uri=True, timeout=3)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


def snapshot(path=DB):
    with closing(open_db(path,"ro")) as db:
        with db:
            db.execute("BEGIN")
            s = status(db)
            ids = [r[0] for r in db.execute("SELECT id FROM conversation_candidates ORDER BY id")]
            refs = [list(r) for r in db.execute(
                "SELECT id,source_ref,observed_date FROM conversation_sources ORDER BY id,source_ref,observed_date")]
            s.update(projects=db.execute("SELECT COUNT(*) FROM projects").fetchone()[0],
                     reviewed_facts=db.execute("SELECT COUNT(*) FROM facts").fetchone()[0],
                     candidate_digest=fingerprint(ids), provenance_digest=fingerprint(refs),
                     reviewed_digest=inventory(db)["digest"], training=False)
            return json.dumps(s,sort_keys=True)


def migrate(root=ROOT):
    root=Path(root)
    dbpath=root/"reviewed-v1.sqlite3"
    bridge=root/"bridge.py"
    raw=existing(bridge).read_bytes()
    text=raw.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    hook = HOOK.replace("\n",newline)
    anchor = "    node = platform.node()"+newline
    if hook in text:
        print(snapshot(dbpath))
        return
    if TAG in text or text.count(anchor) != 1:
        raise ValueError("Bridge changed; manual review required")
    updated=text.replace(anchor,hook,1).encode()
    compile(updated,str(bridge),"exec")
    stamp=str(time.time_ns())
    backup=root/("reviewed-v1.sqlite3.pre-conversation-"+stamp)
    old=root/("bridge.py.pre-conversation-"+stamp)
    tmp=root/("bridge.py.conversation-"+stamp+".tmp")
    with closing(open_db(dbpath,"rw")) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":
            raise ValueError("Existing DB integrity failure")
        fd=os.open(backup,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        deadline=time.monotonic()+10
        def progress(*args):
            if time.monotonic()>deadline:
                raise TimeoutError("Backup exceeded time budget")
        with closing(sqlite3.connect(backup)) as dst:
            db.backup(dst,pages=32,progress=progress)
            if dst.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise ValueError("Backup integrity failure")
        queue(db)
    with old.open("xb") as f:
        f.write(raw)
    with tmp.open("xb") as f:
        f.write(updated)
    for p in (old,tmp):
        p.chmod(bridge.stat().st_mode & 0o777)
    if bridge.read_bytes()!=raw:
        raise ValueError("Concurrent bridge change; backup retained")
    os.replace(tmp,bridge)
    print(snapshot(dbpath))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sp=parser.add_subparsers(dest="action",required=True)
    sp.add_parser("install")
    sp.add_parser("status")
    s=sp.add_parser("stage")
    s.add_argument("input",type=Path)
    s.add_argument("--approve-local",required=True,action="store_true")
    args=parser.parse_args()
    if args.action=="install":
        migrate()
    elif args.action=="status":
        print(snapshot())
    else:
        with closing(open_db(DB,"rw")) as db:
            result=stage(db,load(args.input),approved=args.approve_local)
        print(json.dumps(result,sort_keys=True))
        print(snapshot())

if __name__=="__main__":
    main()
