#!/usr/bin/env python3
"""Low-overhead Mac resource monitoring; no build execution."""
import argparse, datetime as dt, json, os, re, subprocess
from collections import Counter
from pathlib import Path
from orchestrator import ROOT, atomic, host_info

BUILD_TOOLS = re.compile(r"^(swiftc|swift-frontend|swift-build|xcodebuild|clang(?:\+\+)?(?:-\d+)?|gcc(?:-\d+)?|g\+\+|cc1(?:plus)?|cmake|ninja|make|gmake|quartus(?:_[\w]+)?|rustc|cargo|ld)$", re.I)

def build_counts(raw):
    return dict(sorted(Counter(Path(line.strip()).name for line in raw.splitlines() if BUILD_TOOLS.fullmatch(Path(line.strip()).name)).items()))

def snapshot():
    host=host_info()
    try:
        # Never capture process arguments, project paths or secrets.
        p=subprocess.run(["/bin/ps","-axo","comm="],capture_output=True,text=True,timeout=5,check=True)
        counts=build_counts(p.stdout)
        observed=True
    except (OSError,subprocess.SubprocessError):
        counts={}; observed=False
    gate=host["gate"]
    if not observed:
        gate["heavy_builds"]="blocked"; gate["reasons"].append("Build process observation unavailable")
    if counts:
        gate["heavy_builds"]="blocked"; gate["reasons"].append("Existing build tools observed; avoid competing heavy tasks")
    from build_guard import evaluate, sample
    host["compilation_gate"]=evaluate(host["free_bytes"],sample(),observed,counts)
    from resource_policy import apply_mobile_gate, local_policy
    apply_mobile_gate(host, local_policy())
    return {"schema":1,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"device":"MacBookPro","host":host,"build_processes":counts,"process_observation":observed,"mode":"observe_only"}

def render(d):
    h=d["host"]
    return "\n".join(["# XTREME — MacBook Pro live status","",f"Observed (UTC): {d['observed_at']}","",f"- Architecture: {h['architecture']}",f"- Logical CPU cores: {h['logical_cores']}",f"- Free disk: {h['free_gib']} GiB",f"- Load (1m): {h['load_1m']}",f"- Swap: {h['swap_used_mib']} MiB",f"- Build-tool processes observed: {sum(d['build_processes'].values())}",f"- Heavy compute/training gate: **{h['gate']['heavy_builds']}**", f"- Serial compilation gate: **{h.get('compilation_gate',{}).get('status','unknown')}**",*["  - "+r for r in h["gate"]["reasons"]],"","Monitoring only; no project builds are executed or stopped.",""])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"state")
    parser.add_argument("--drive",type=Path)
    args=parser.parse_args()
    d=snapshot()
    report=render(d)
    d["drive_status"]="not_configured"
    if args.drive:
        drive=args.drive.expanduser()
        if drive.name!="XTREME Development Orchestrator" or not drive.is_dir():
            d["drive_status"]="unavailable"
        else:
            try:
                atomic(drive/"HOST-STATUS.md",report)
                d["drive_status"]="written_to_mount"
            except OSError:
                d["drive_status"]="write_failed"
    atomic(args.output/"host-status.json",json.dumps(d,indent=2)+"\n")
    atomic(args.output/"HOST-STATUS.md",report)
    print(json.dumps(d))
if __name__=="__main__":
    main()
