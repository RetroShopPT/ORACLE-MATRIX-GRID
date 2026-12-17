"""Experimental, one-shot GRID coordinator using pinned OpenSSH transport."""
import argparse
import ipaddress
import json
import re
import secrets
import sqlite3
import subprocess
import time
from pathlib import Path
import grid_agent as g

def ssh_args(target,identity,known_hosts):
    user,sep,host=target.partition("@")
    if not sep or not re.fullmatch(r"[a-zA-Z0-9_-]+",user):
        raise g.Rejected("explicit authorized user required")
    g.endpoint(host)
    for p in (identity,known_hosts):
        if not p.is_file():raise g.Rejected("pinned SSH files required")
    return ["/usr/bin/ssh","-T","-i",str(identity),"-o","IdentitiesOnly=yes","-o","BatchMode=yes",
            "-o","StrictHostKeyChecking=yes","-o","UserKnownHostsFile="+str(known_hosts),
            "-o","ConnectTimeout=5",target,'python3 -B "$HOME/ORACLE-Grid-SSH/tools/matrix_grid_worker/ssh_probe.py"']

def validate(raw,jid,kind):
    r=g.decode(raw)
    if not isinstance(r,dict) or set(r)!={"id","kind","result"} or r["id"]!=jid or r["kind"]!=kind:
        raise g.Rejected("result does not match job")
    g.check_result(kind,r["result"])
    return r["result"]

def dispatch(target,identity,known_hosts,queue,kind):
    args=ssh_args(target,identity,known_hosts)
    c=g.open_db(queue)
    key=secrets.token_bytes(32);keys={"linux-01":key}
    try:
        # Each invocation uses a fresh queue file or a prior fully drained queue.
        if c.execute("SELECT 1 FROM jobs WHERE state IN ('queued','leased')").fetchone():
            raise g.Rejected("unresolved prior job; review before dispatch")
        jid=g.enqueue(c,"linux-01",kind)
        job=g.process(c,g.packet(key,"linux-01","claim",{}),keys)["job"]
        if job is None or job["id"]!=jid:raise g.Rejected("lease unavailable")
        t=time.monotonic()
        try:
            p=subprocess.run(args,input=g.canonical({"id":jid,"kind":kind}),capture_output=True,timeout=45,check=True)
            result=validate(p.stdout,jid,kind)
        except (OSError,ValueError,subprocess.SubprocessError):
            # Leave leased for review; never automatically resend.
            raise
        done=g.process(c,g.packet(key,"linux-01","finish",{"id":jid,"result":result}),keys)
        return {"job":{"id":jid,"kind":kind},"result":result,"state":done["state"],
                "roundtrip_ms":int((time.monotonic()-t)*1000),"transport":"pinned_ssh"}
    finally:c.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target",required=True);p.add_argument("--identity",type=Path,required=True)
    p.add_argument("--known-hosts",type=Path,required=True);p.add_argument("--queue",type=Path,required=True)
    p.add_argument("--kind",choices=sorted(g.KINDS),required=True)
    a=p.parse_args()
    print(json.dumps(dispatch(a.target,a.identity,a.known_hosts,a.queue,a.kind)))
if __name__=="__main__":main()
