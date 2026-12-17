"""Explicit, read-only GitHub branch provenance verification; no fetch/push."""
import argparse, datetime as dt, json, os, re, subprocess
from orchestrator import ROOT, atomic, MIN_FREE_GIB
from scheduler import disk_floor_ok
from host_engine import project_checkout, git_summary

def remote_sha(repo,root,branch):
    if not branch or branch=="HEAD" or branch.startswith("-") or not re.fullmatch(r"[A-Za-z0-9._/-]{1,200}",branch):
        raise ValueError("Explicit safe local branch required")
    ref="refs/heads/"+branch
    # Canonical verified GitHub HTTPS URL, not an arbitrary remote command.
    url="https://github.com/"+repo+".git"
    env={**os.environ,"GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0"}
    r=subprocess.run(["git","-C",str(root),"ls-remote","--exit-code",url,ref],env=env,capture_output=True,text=True,timeout=12,check=True)
    lines=r.stdout.strip().splitlines()
    if len(lines)!=1:raise ValueError("Unexpected remote ref response")
    sha,name=lines[0].split("\t")
    if name!=ref or not re.fullmatch(r"[a-f0-9]{40,64}",sha):raise ValueError("Invalid remote ref")
    return sha

def verify(project,checkout,remote=False):
    root,repo=project_checkout(project,checkout);g=git_summary(root)
    result={"project":project,"repo":repo,"branch":g["branch"],"local_commit":g["commit"],"tracked_changed_entries":g["tracked_changed_entries"],"remote_verified":False,"remote_commit":None,"matches":None,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"mutated_repository":False}
    if remote:
        sha=remote_sha(repo,root,g["branch"]);result.update(remote_verified=True,remote_commit=sha,matches=sha==g["commit"])
    return result
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("project");p.add_argument("--checkout",required=True);p.add_argument("--remote",action="store_true");p.add_argument("--record",action="store_true")
    a=p.parse_args(argv);r=verify(a.project,a.checkout,a.remote)
    if a.record:
        if a.project.casefold()!="oracle":raise ValueError("Only ORACLE provenance report can be recorded here")
        if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):raise ValueError("Disk reserve")
        atomic(ROOT/"state/github-provenance.json",json.dumps(r,indent=2)+"\n")
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
