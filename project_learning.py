"""Cross-project metadata learning; no source content, code transfer or modification."""
import argparse, datetime as dt, json, os, re, subprocess, time, fcntl
from pathlib import Path
from orchestrator import ROOT, atomic, repo_key
from olie import guardian
from mlx_runtime import sufficient
from oracle_platform import transfer_candidate,candidate_store
STATE=ROOT/"state";REPORT=STATE/"project-learning.json"
# No private project mappings are shipped. Configure explicitly for your installation.
PAIRS={}
PROJECTS=tuple(PAIRS)
def git(path,*args):
    return subprocess.check_output(["git","-C",str(path),*args],stderr=subprocess.DEVNULL,timeout=5).decode("utf-8","replace").strip()
def categories(names):
    out=set()
    for name in names:
        n=name.lower()
        if re.search(r"(^|/)(tests?|specs?)(/|_|\.)|test_.*\.py$|tests\.swift$",n):out.add("test coverage")
        if Path(n).name in ("cmakelists.txt","makefile","package.swift","cargo.toml","pyproject.toml") or n.startswith(".github/workflows/"):out.add("build and CI")
        if n.endswith(".md") or n.startswith("docs/"):out.add("documentation")
        suffix=Path(n).suffix
        language={".s":"assembly (architecture unverified)",".asm":"assembly (architecture unverified)",".metal":"Metal",".swift":"Swift",".cpp":"C++",".cc":"C++",".cxx":"C++",".v":"Verilog",".sv":"SystemVerilog",".vhd":"VHDL",".vhdl":"VHDL"}.get(suffix)
        if language:out.add(language+" file metadata")
    return sorted(out)
def observe(config,inventory):
    repo_map={r["repo"].casefold():r for r in inventory["repositories"]}
    roots={p.name:p for p in (Path(x).expanduser().resolve() for x in config["local_roots"])}
    streams={s["name"]:s["repo"] for s in config["streams"]}
    out=[]
    for project in PROJECTS:
        repo=streams.get(project);entry=repo_map.get((repo or "").casefold())
        if not entry or entry.get("archived"):continue
        checkouts=entry.get("checkouts",[])
        for ck in checkouts[:2]:
            try:
                root=roots[ck["root"]];raw=root/ck["checkout"];p=raw.resolve(strict=True)
                if root not in p.parents or p!=raw or Path(git(p,"rev-parse","--show-toplevel")).resolve()!=p or repo_key(git(p,"config","--get","remote.origin.url"))!=repo.casefold():continue
                sha=git(p,"rev-parse","HEAD")
                if not re.fullmatch(r"[a-f0-9]{40}",sha):continue
                names=git(p,"diff-tree","--no-commit-id","--name-only","-r","HEAD").splitlines()[:1000]
                out.append({"project":project,"repo":repo,"commit":sha,"categories":categories(names),"source":"local committed file metadata; remote/test status unverified"})
            except (OSError,ValueError,KeyError,subprocess.SubprocessError):continue
    return out
def run(auto=False):
    if not sufficient(0):return {"status":"disk_gate"}
    g=guardian(False)
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    bucket=int(time.time())//3600
    with (STATE/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not guardian(False)["allowed"]:return {"status":"deferred"}
        try:previous=json.loads(REPORT.read_text())
        except (OSError,ValueError):previous={}
        if auto and previous.get("bucket")==bucket:return {"status":"already_observed"}
        conf=json.loads((ROOT/"config.json").read_text());inv=json.loads((STATE/"inventory.json").read_text())
        observations=observe(conf,inv);old={(r["project"],r["commit"]) for r in previous.get("observations",[])}
        found=[];new=0;sources=set()
        for r in observations:
            if (r["project"],r["commit"]) not in old:new+=1
            if len(found)>=3 or not r["categories"] or r["project"] in sources:continue
            target=PAIRS[r["project"]]
            ref="https://github.com/"+r["repo"]+"/commit/"+r["commit"]
            proposal=transfer_candidate(r["project"],target,"Review "+", ".join(r["categories"])[:100]+" lessons from locally observed commit",ref)
            result=candidate_store(proposal)
            if result["created"]:found.append(proposal);sources.add(r["project"])
        d={"status":"observed","bucket":bucket,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"observations":observations,"new_commit_observations":new,"proposals_created":len(found),"proposals":found,"automatic":auto,"automatic_application":False,"note":"Observed committed metadata only. No project source was read or used for training; no test/remote claims. Proposals require review."}
        atomic(REPORT,json.dumps(d,indent=2)+"\n");return d
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["run","status"]);p.add_argument("--drive",type=Path);a=p.parse_args(argv)
    d=run() if a.command=="run" else json.loads(REPORT.read_text()) if REPORT.is_file() else {"status":"not_observed"}
    if a.drive:
        x=a.drive.expanduser()
        if x.name!="XTREME Development Orchestrator" or not x.is_dir() or not sufficient(0):raise ValueError("Dedicated Drive folder required")
        atomic(x/"PROJECT-LEARNING.md","# ORACLE cross-project learning\n\n"+json.dumps(d,indent=2)+"\n")
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
