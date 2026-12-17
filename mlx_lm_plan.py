"""Read-only public metadata budget for MLX-LM; never installs or downloads weights."""
import argparse, datetime as dt, json, subprocess
from pathlib import Path
from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
from pip._vendor.packaging.tags import sys_tags
from pip._vendor.packaging.specifiers import SpecifierSet
from pip._vendor.packaging.version import Version
from mlx_runtime import available_bytes, BUFFER, status as core_status
from orchestrator import ROOT, atomic, MIN_FREE_GIB
from olie import guardian
VERSION="0.32.2"
PINS={"mlx-lm":VERSION,"tokenizers":"0.23.3","pydantic-core":"2.50.5"}
MODELS=("mlx-community/SmolLM2-135M-Instruct-8bit","mlx-community/Qwen2.5-0.5B-Instruct-4bit")
HOME=ROOT/"state"/"olie"
def fetch(url):
    return json.loads(subprocess.check_output(["/usr/bin/curl","-fsS","--max-time","12","--max-filesize","16777216",url],timeout=15))
def choose_wheel(files,tags):
    candidates=[]
    for f in files:
        if f.get("yanked") or not f.get("filename","").endswith(".whl"):continue
        try:_,_,_,wheel_tags=parse_wheel_filename(f["filename"])
        except ValueError:continue
        if wheel_tags & tags and isinstance(f.get("size"),int) and f["size"]>0:
            candidates.append(f)
    return min(candidates,key=lambda x:(x["size"],x["filename"])) if candidates else None
def active_requirement(raw,extras):
    r=Requirement(raw)
    if r.marker and not any(r.marker.evaluate({"extra":e}) for e in {"",*extras}):return None
    return r
def resolve(get=fetch,tags=None):
    """Latest compatible metadata candidate; conflicts are reported, not backtracked."""
    tags=set(sys_tags()) if tags is None else tags
    todo=[Requirement("mlx-lm=="+VERSION)]; nodes={}; conflicts=[]; seen=set()
    installed={"mlx":"0.32.5","mlx-metal":"0.32.5"} if core_status()["runtime_installed"] else {}
    while todo and len(nodes)<50:
        r=todo.pop(0);name=canonicalize_name(r.name)
        if r.url:conflicts.append(name+": direct URL rejected");continue
        if name in installed:
            if not r.specifier.contains(installed[name],prereleases=True):conflicts.append(name+": installed version conflict")
            continue
        if name not in nodes:
            suffix="/"+PINS[name] if name in PINS else ""
            try:
                d=get("https://pypi.org/pypi/"+name+suffix+"/json")
                version=d["info"]["version"]
                if name in PINS and version!=PINS[name]:raise ValueError("pin mismatch")
                p=SpecifierSet(d["info"].get("requires_python") or "")
                import platform
                if not p.contains(platform.python_version(),prereleases=True):raise ValueError("Python constraint")
                wheel=choose_wheel(d["urls"],tags)
                if not wheel:raise ValueError("no compatible wheel")
                nodes[name]={"version":version,"wheel":wheel["filename"],"compressed_bytes":wheel["size"],"sha256":wheel["digests"]["sha256"],"requires":d["info"].get("requires_dist") or []}
            except (ValueError,KeyError,OSError,subprocess.SubprocessError) as e:
                conflicts.append(name+": "+type(e).__name__);continue
        n=nodes[name]
        if not r.specifier.contains(Version(n["version"]),prereleases=True):conflicts.append(name+": version constraint "+str(r.specifier));continue
        key=(name,tuple(sorted(r.extras)))
        if key in seen:continue
        seen.add(key)
        for raw in n["requires"]:
            dep=active_requirement(raw,r.extras)
            if dep:todo.append(dep)
    if todo:conflicts.append("dependency graph limit")
    return {"packages":{k:{a:b for a,b in v.items() if a!="requires"} for k,v in sorted(nodes.items())},"conflicts":sorted(set(conflicts)),"compressed_bytes":sum(v["compressed_bytes"] for v in nodes.values()),"complete_candidate":not conflicts}
def model_metadata(repo,get=fetch):
    d=get("https://huggingface.co/api/models/"+repo+"?blobs=true")
    files=[f for f in d.get("siblings",[]) if not f["rfilename"].startswith(".") and f["rfilename"]!="README.md"]
    known=all(isinstance(f.get("size"),int) for f in files)
    return {"repo":repo,"revision":d.get("sha"),"license":d.get("cardData",{}).get("license"),"files":len(files),"bytes":sum(f["size"] for f in files) if known else None,"weights_bytes":sum(f["size"] for f in files if f["rfilename"].endswith(".safetensors")) if known else None,"metadata_only":True}
def plan():
    deps=resolve(); models=[]
    for name in MODELS:
        try:models.append(model_metadata(name))
        except (ValueError,KeyError,OSError,subprocess.SubprocessError) as e:models.append({"repo":name,"error":type(e).__name__})
    free=available_bytes()
    for m in models:
        if m.get("bytes") is not None:
            m["compressed_lower_bound_plus_buffer"]=m["bytes"]+deps["compressed_bytes"]+BUFFER
            m["fits_lower_bound"]=free>=m["compressed_lower_bound_plus_buffer"]
    gate=guardian(True)
    return {"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"version":VERSION,"dependency_candidates":deps,"model_candidates":models,"free_headroom_bytes":free,"minimum_free_gib":MIN_FREE_GIB,"buffer_bytes":BUFFER,"gate_allowed":gate["allowed"],"gate_reasons":gate["reasons"],"install_authorized":False,"note":"Metadata only. Compressed sizes are lower bounds, not an installation budget. Exact expanded wheel sizes and staging space must be verified before installation. No model or package downloads; no execution."}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--refresh",action="store_true");p.add_argument("--drive",type=Path);a=p.parse_args(argv)
    dest=HOME/"mlx-lm-plan.json"
    if a.refresh:
        d=plan();atomic(dest,json.dumps(d,indent=2)+"\n")
    else:d=json.loads(dest.read_text()) if dest.is_file() else {"status":"not_observed"}
    if a.drive:
        path=a.drive.expanduser()
        if path.name!="XTREME Development Orchestrator" or not path.is_dir() or available_bytes()<BUFFER:raise ValueError("Dedicated Drive folder and disk headroom required")
        atomic(path/"MLX-LM-PLAN.md","# ORACLE MLX-LM budget and dependency plan\n\n"+json.dumps(d,indent=2)+"\n")
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
