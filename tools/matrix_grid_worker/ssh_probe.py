"""One fixed synthetic GRID task over authenticated SSH stdin/stdout.
No arbitrary source, paths or shell commands are accepted.
"""
import fcntl
import json
import os
import sys
import tempfile
from pathlib import Path
import grid_agent as g

def handle(raw, work):
    request=g.decode(raw)
    if not isinstance(request,dict) or set(request)!={"kind","id"}:
        raise g.Rejected("invalid request")
    kind,jid=request["kind"],request["id"]
    if not isinstance(kind,str) or kind not in g.KINDS or not isinstance(jid,str) or not g.ID.fullmatch(jid):
        raise g.Rejected("unreviewed job")
    if os.getloadavg()[0]>=max(1,(os.cpu_count() or 1)/2) or not g.resource_ok(work):
        result={"status":"blocked","digest":None,"elapsed_ms":0}
    else:
        result=g.run_probe(kind,work,Path("/usr/bin/gcc"))
    g.check_result(kind,result)
    return {"id":jid,"kind":kind,"result":result}

def main():
    raw=sys.stdin.buffer.read(g.MAX_BODY+1)
    if len(raw)>g.MAX_BODY:raise g.Rejected("oversize request")
    home=Path.home()/".local/state/oracle-grid/ssh-probe"
    home.mkdir(mode=0o700,parents=True,exist_ok=True)
    if home.is_symlink() or home.stat().st_uid!=os.getuid() or home.stat().st_mode&0o077:
        raise g.Rejected("unsafe work directory")
    with (home/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(dir=home,prefix="job-") as work:
            print(json.dumps(handle(raw,Path(work)),separators=(",",":")))
if __name__=="__main__":main()
