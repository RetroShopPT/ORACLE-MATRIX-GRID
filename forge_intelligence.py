#!/usr/bin/env python3
"""Read-only build intelligence and exact reviewed-context binding, no independent build dispatch."""
import argparse, datetime as dt, hashlib, json, os, re, shutil, statistics, sys
from pathlib import Path
from orchestrator import ROOT, atomic
from platform_operations import regular_read
STATE=ROOT/"state"; HOME=STATE/"platform"
RECIPES=("swift-test","cmake-build")
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def sha(payload):return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
def tool_identity(kind):
    if kind not in RECIPES:raise ValueError("Unsupported build recipe")
    exe="/usr/bin/swift" if kind=="swift-test" else shutil.which("cmake")
    if not exe:raise ValueError("Build tool unavailable")
    path=Path(exe).resolve(strict=True);m=path.stat()
    if not path.is_file() or not os.access(path,os.X_OK):raise ValueError("Build tool not executable")
    return {"path":str(path),"size":m.st_size,"mtime_ns":m.st_mtime_ns,"device":m.st_dev,"inode":m.st_ino}
def file_identity(root,relative,required=True):
    try:
        raw=regular_read(root,relative,1024*1024)
        return {"sha256":hashlib.sha256(raw).hexdigest(),"size":len(raw)}
    except FileNotFoundError:
        if required:raise ValueError("Missing build input: "+relative)
        return None
def build_context(root,kind,identity=None):
    """Fingerprint committed checkout plus selected real manifests; tool metadata is not a version guarantee."""
    if kind not in RECIPES:raise ValueError("Unsupported build recipe")
    if kind=="swift-test":
        files={"Package.swift":file_identity(root,"Package.swift"),"Package.resolved":file_identity(root,"Package.resolved",False)}
    else:
        files={"CMakeLists.txt":file_identity(root,"CMakeLists.txt"),"build/CMakeCache.txt":file_identity(root,"build/CMakeCache.txt")}
        data=regular_read(root,"build/CMakeCache.txt",1024*1024).decode("utf-8",errors="replace")
        if f"CMAKE_HOME_DIRECTORY:INTERNAL={root}" not in data.splitlines():raise ValueError("CMake cache source mismatch")
    return {"recipe":kind,"files":files,"tool":tool_identity(kind) if identity is None else identity,"architecture":os.uname().machine,"jobs":2}
def approval_fingerprint(params,context):
    fields={k:params[k] for k in ("project","repo","checkout","commit","branch")}
    return sha({"target":fields,"context":context})
def assert_approval(approved,current):
    a=approved.get("build_fingerprint");b=current.get("build_fingerprint")
    if not a or not b:raise ValueError("Missing build context approval; re-enqueue for review")
    if a!=b:raise ValueError("Build inputs or tool identity changed after approval; re-enqueue for review")
def inspect(project,checkout,kind):
    from host_engine import project_checkout,git_summary
    from monitor import snapshot
    root,repo=project_checkout(project,checkout);g=git_summary(root);h=snapshot()["host"]
    result={"project":project,"repo":repo,"branch":g["branch"],"commit":g["commit"],"tracked_changes":g["tracked_changed_entries"],"heavy_gate":h["gate"],"recipe":kind,"automatic_execution":False}
    try:
        c=build_context(root,kind)
        p={"project":project,"repo":repo,"checkout":str(root),"commit":g["commit"],"branch":g["branch"]}
        result.update({"context_fingerprint":approval_fingerprint(p,c),"manifest_names":list(c["files"]),"context_status":"observed"})
    except (OSError,ValueError) as e:
        result.update({"context_status":"unavailable","reason":str(e)})
    return result
PATTERNS={
 "compiler_error":r"\b(?:fatal )?error:",
 "compiler_warning":r"\bwarning:",
 "linker_error":r"undefined symbols?|undefined reference|linker command failed",
 "missing_dependency":r"no such module|module not found|could not find package|cannot find -l",
 "resource_failure":r"out of memory|no space left on device|cannot allocate memory",
 "test_failure_marker":r"test(?: case)? .* failed|assertion failed|assertionfailure",
}
def classify(data):
    lines=data.decode("utf-8",errors="replace").splitlines()
    counts={key:sum(bool(re.search(p,line,re.I)) for line in lines) for key,p in PATTERNS.items()}
    return {"bytes":len(data),"lines":len(lines),"sha256":hashlib.sha256(data).hexdigest(),"markers":counts,"raw_lines_transferred":False,
            "note":"Pattern counts are indicators, not independently verified build failures or test results"}
def job_history(records):
    groups={}
    for r in records:
        try:
            if r["status"] not in ("failed","succeeded"):continue
            if r["kind"] not in ("self-test","refresh",*RECIPES):continue
            seconds=(dt.datetime.fromisoformat(r["finished"])-dt.datetime.fromisoformat(r["started"])).total_seconds()
            if seconds<0:continue
            p=json.loads(r["params"])
            if not isinstance(p,dict):continue
            # Legacy internal jobs lack pinned context. Aggregate observation only.
            fp=p.get("build_fingerprint") if r["kind"] in RECIPES else None
            if not isinstance(fp,str) or not re.fullmatch(r"[a-f0-9]{64}",fp):fp=None
            key=(r["kind"],p.get("project") if fp else None,fp)
            groups.setdefault(key,[]).append((seconds,r["status"]))
        except (ValueError,TypeError,KeyError,AttributeError):continue
    out=[]
    for (recipe,project,fp),samples in groups.items():
        good=[v for v,s in samples if s=="succeeded"];n=len(samples)
        out.append({"recipe":recipe,"project":project,"context_fingerprint":fp,"observations":n,"succeeded":len(good),"failed":n-len(good),
                    "mean_observed_seconds":round(statistics.mean(v for v,s in samples),3),
                    "median_success_seconds":round(statistics.median(good),3) if fp and len(good)>=5 else None,
                    "status":"descriptive_exact_context" if fp and len(good)>=5 else "insufficient_comparable_observations"})
    return out
def history():
    from oracle_platform import rows
    r=rows(STATE/"scheduler.sqlite3","SELECT id,kind,params,status,started,finished FROM jobs WHERE status IN ('failed','succeeded') ORDER BY id DESC LIMIT 200")
    return {"history_available":r is not None,"observations":job_history(r or []),"note":"Measured scheduler durations only; no predicted memory, failure probability or equivalent cache state asserted"}
def analyze_job(job_id):
    from oracle_platform import rows
    if not 1<=job_id<=2**31-1:raise ValueError("Invalid job ID")
    r=rows(STATE/"scheduler.sqlite3","SELECT kind,status,note FROM jobs WHERE id=?",(job_id,))
    if not r or r[0]["status"] not in ("failed","succeeded"):raise ValueError("Completed scheduler job required")
    if r[0]["kind"] not in ("self-test","refresh"):raise ValueError("Only ORACLE internal jobs supported; project logs require separately scoped host recipe")
    notes=json.loads(r[0]["note"] or "[]");logs=[]
    for i,step in enumerate(notes[:2],1):
        try:
            raw=regular_read(STATE,f"job-{job_id}-{i}.log",1024*1024)
            logs.append({"step":i,"exit_code":step.get("exit_code"),"truncated":step.get("log_truncated"),**classify(raw)})
        except (OSError,ValueError):logs.append({"step":i,"status":"log_unavailable"})
    return {"job_id":job_id,"kind":r[0]["kind"],"recorded_status":r[0]["status"],"logs":logs,"execution_performed":False}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest="cmd",required=True)
    sp.add_parser("history")
    x=sp.add_parser("inspect");x.add_argument("project");x.add_argument("--checkout",required=True);x.add_argument("--recipe",choices=RECIPES,required=True)
    x=sp.add_parser("analyze-job");x.add_argument("id",type=int)
    x=sp.add_parser("export");x.add_argument("--drive",type=Path,required=True)
    a=p.parse_args(argv)
    if a.cmd=="inspect":out=inspect(a.project,a.checkout,a.recipe)
    elif a.cmd=="analyze-job":out=analyze_job(a.id)
    else:
        out=history()
        if a.cmd=="export":
            dest=a.drive.expanduser()
            if dest.name!="XTREME Development Orchestrator" or not dest.is_dir():raise ValueError("Dedicated Drive folder required")
            out["observed_at"]=now()
            text="# ORACLE Forge — Build Intelligence\n\n"+json.dumps(out,ensure_ascii=False,indent=2)+"\n"
            atomic(HOME/"FORGE.md",text);atomic(dest/"ORACLE-FORGE.md",text)
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
