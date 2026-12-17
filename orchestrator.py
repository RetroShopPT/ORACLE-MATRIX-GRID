#!/usr/bin/env python3
"""XTREME Development Orchestrator: read-only discovery and resource gate."""
import argparse, datetime as dt, json, os, pathlib, re, shutil, subprocess, tempfile
from collections import defaultdict
ROOT=pathlib.Path(__file__).resolve().parent
GIB=1024**3
MIN_FREE_GIB=25
def command(args, timeout=30):
    p=subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if p.returncode: raise RuntimeError(f"{args[0]} failed (exit {p.returncode})")
    return p.stdout.strip()
def atomic(path, content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        f.write(content); temp=f.name
    os.replace(temp,path)
def repo_key(remote):
    # Only accept GitHub repository names; never store the raw remote URL.
    m=re.fullmatch(r"(?:https://(?:[^/@]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)([\w.-]+/[\w.-]+?)(?:\.git)?/?",remote)
    return m.group(1).lower() if m else None
def capacity(free_gib, load, cores, swap_used_mib=0):
    reasons=[]
    if free_gib<MIN_FREE_GIB: reasons.append(f"Free disk below {MIN_FREE_GIB} GiB")
    if load>=cores*0.8: reasons.append("CPU load above 80% of logical cores")
    if swap_used_mib>=2048: reasons.append("Swap use at least 2 GiB")
    return {"heavy_builds":"blocked" if reasons else "eligible_for_review","reasons":reasons,"min_free_gib":MIN_FREE_GIB}
def host_info():
    cores=os.cpu_count() or 1
    free_bytes=shutil.disk_usage(pathlib.Path.home()).free
    free=free_bytes/GIB
    load=round(os.getloadavg()[0],2)
    swap=None
    try:
        s=command(["sysctl","-n","vm.swapusage"])
        m=re.search(r"used\s*=\s*([\d.]+)([MG])",s)
        if m: swap=float(m.group(1))*(1024 if m.group(2)=="G" else 1)
    except (RuntimeError,FileNotFoundError): pass
    gate=capacity(free,load,cores,swap or 0)
    if swap is None:
        gate["heavy_builds"]="blocked"; gate["reasons"].append("Swap metric unavailable")
    return {"architecture":os.uname().machine,"logical_cores":cores,"free_gib":round(free,2),"free_bytes":free_bytes,"load_1m":load,"swap_used_mib":swap,"gate":gate}
def github(owners):
    result=[]; errors=[]
    for owner in owners:
        try:
            rows=json.loads(command(["gh","repo","list",owner,"--limit","1000","--json","nameWithOwner,isArchived,isFork,defaultBranchRef,updatedAt,url"],60))
            if len(rows)>=1000: errors.append(owner+": listing cap reached")
            for r in rows:
                result.append({"repo":r["nameWithOwner"],"branch":(r.get("defaultBranchRef") or {}).get("name"),"archived":r["isArchived"],"fork":r["isFork"],"updated_at":r["updatedAt"],"url":r["url"]})
        except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as e:
            errors.append(owner+": "+type(e).__name__)
    return result,errors
def discover_local(roots,repo_names):
    matches=defaultdict(list); unmatched=[]; errors=[]
    for root in roots:
        root=pathlib.Path(root).expanduser()
        if not root.is_dir(): errors.append(str(root.name)+": missing"); continue
        def walk_error(exc): errors.append(root.name+": traversal error")
        for path, dirs, files in os.walk(root,followlinks=False,onerror=walk_error):
            p=pathlib.Path(path)
            if ".git" in dirs or ".git" in files:
                dirs[:]=[]
                try:
                    key=repo_key(command(["git","-C",path,"config","--get","remote.origin.url"],3))
                    branch=command(["git","-C",path,"rev-parse","--abbrev-ref","HEAD"],3)
                    sha=command(["git","-C",path,"rev-parse","--short","HEAD"],3)
                    row={"checkout":str(p.relative_to(root)),"root":root.name,"branch":branch,"commit":sha}
                    if key in repo_names: matches[key].append(row)
                    else: unmatched.append(row)
                except (RuntimeError, OSError, subprocess.TimeoutExpired): errors.append(p.name+": git metadata unavailable")
                continue
            dirs[:]=[d for d in dirs if not d.startswith(".") and d not in {"node_modules","build","DerivedData","vendor","__pycache__","Library"}]
            if len(p.relative_to(root).parts)>=2: dirs[:]=[]
    return matches,unmatched,errors
def markdown(data):
    h=data["host"]; g=h["gate"]
    lines=["# XTREME Development Orchestrator — Status", "", "Observed: "+data["observed_at"], "",f"Repositories: {len(data['repositories'])} | Local checkouts matched: {data['matched_checkouts']} | Unmatched checkouts: {len(data['unmatched_checkouts'])}", "",f"Host: {h['architecture']} · {h['logical_cores']} cores · {h['free_gib']} GiB free · load {h['load_1m']}", "", "Heavy builds: **"+g["heavy_builds"]+"**", *["- "+r for r in g["reasons"]], "", "## Repositories", "", "| Repository | Default branch | Local copies | State |", "|---|---|---:|---|"]
    for r in data["repositories"]:
        lines.append(f"| [{r['repo']}]({r['url']}) | {r['branch'] or '—'} | {len(r['checkouts'])} | {'archived' if r['archived'] else 'registered'} |")
    lines+=["","## Project streams (mapping candidates, not verified build status)",""]
    for p in data["streams"]: lines.append(f"- **{p['name']}** — {p['repo'] or 'repository mapping pending'}")
    lines+=["","## Memory links",""]+[f"- [{x['name']}]({x['url']})" for x in data["memory_links"]]
    lines+=["","## Discovery warnings",""]+[f"- {x}" for x in data["warnings"]]
    lines+=["","No project code modified; no builds launched. Registration does not mean tests passed.",""]
    return "\n".join(lines)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=pathlib.Path,default=ROOT/"config.json")
    parser.add_argument("--output",type=pathlib.Path,default=ROOT/"state")
    parser.add_argument("--drive",type=pathlib.Path,help="Existing Orchestrator folder inside the mounted Drive")
    args=parser.parse_args()
    conf=json.loads(args.config.read_text())
    repos,warnings=github(conf["owners"])
    names={r["repo"].lower() for r in repos}
    matches,unmatched,errors=discover_local(conf["local_roots"],names)
    for r in repos: r["checkouts"]=matches.get(r["repo"].lower(),[])
    snapshot={"schema":1,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"host":host_info(),"repositories":sorted(repos,key=lambda x:x["repo"].lower()),"matched_checkouts":sum(map(len,matches.values())),"unmatched_checkouts":unmatched,"warnings":warnings+errors,"streams":conf["streams"],"memory_links":conf["memory_links"]}
    raw=json.dumps(snapshot,ensure_ascii=False,indent=2)+"\n"; report=markdown(snapshot)
    atomic(args.output/"inventory.json",raw); atomic(args.output/"STATUS.md",report)
    if args.drive:
        drive=args.drive.expanduser()
        if not drive.is_dir() or drive.name!="XTREME Development Orchestrator": raise SystemExit("Drive destination must be an existing dedicated Orchestrator folder")
        atomic(drive/"inventory.json",raw); atomic(drive/"STATUS.md",report)
    print(json.dumps({"repositories":len(repos),"matched_checkouts":snapshot["matched_checkouts"],"unmatched_checkouts":len(unmatched),"warnings":len(snapshot["warnings"]),"host":snapshot["host"],"drive_written":bool(args.drive)},ensure_ascii=False))
    return 2 if warnings else 0
if __name__=="__main__": raise SystemExit(main())

