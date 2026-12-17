#!/usr/bin/env python3
"""Offline structural checks; untrusted report never grants access."""
import argparse,json,re
from pathlib import Path
from datetime import datetime
KEYS={"schema","collector","node","observed_at","os","cpu","memory","storage","gpu","tools_on_path","observations","execution"}
TOOLS={"git","python","cmake","ninja","clang","gcc","cl","dotnet","quartus_sh","verilator","iverilog","ghdl","nvcc","nvidia-smi","docker","wsl"}
EXEC={"remote_execution","network_requests","benchmark_performed","enrollment_performed"}
def exact(d,keys):
    if not isinstance(d,dict) or set(d)!=set(keys): raise ValueError("Unexpected report fields")
def number(v):
    if v is not None and (type(v) is not int or v<0): raise ValueError("Invalid integer metric")
def string(v):
    if v is not None and (not isinstance(v,str) or len(v)>160 or any(ord(c)<32 for c in v)): raise ValueError("Invalid text metric")
def validate(d):
    exact(d,KEYS)
    if d["schema"]!="matrix-grid.node-audit.v1" or d["collector"] not in {"windows-powershell-1.0.0","linux-python-1.0.0","windows-python-1.2.0"}: raise ValueError("Unknown schema/collector")
    if not isinstance(d["node"],str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,47}",d["node"]): raise ValueError("Invalid node")
    if datetime.fromisoformat(d["observed_at"].replace("Z","+00:00")).tzinfo is None: raise ValueError("Timestamp must include timezone")
    exact(d["os"],{"family","name","version","build","role"})
    for v in d["os"].values():string(v)
    if d["os"]["family"] not in {"Linux","Windows"}:raise ValueError("Unsupported OS")
    exact(d["cpu"],{"architecture","models","logical_cores","physical_cores","utilization_percent"})
    string(d["cpu"]["architecture"])
    if not isinstance(d["cpu"]["models"],list):raise ValueError("Invalid models")
    for v in d["cpu"]["models"]:string(v)
    for k in ("logical_cores","physical_cores"):number(d["cpu"][k])
    u=d["cpu"]["utilization_percent"]
    if u is not None and (type(u) not in (int,float) or not 0<=u<=100):raise ValueError("Invalid CPU use")
    exact(d["memory"],{"total_bytes","available_bytes"})
    for v in d["memory"].values():number(v)
    if not isinstance(d["storage"],list):raise ValueError("Invalid storage")
    aliases=set()
    for v in d["storage"]:
        exact(v,{"alias","total_bytes","free_bytes"})
        if not re.fullmatch(r"disk-[1-9][0-9]*",v["alias"]) or v["alias"] in aliases:raise ValueError("Invalid disk alias")
        aliases.add(v["alias"])
        number(v["total_bytes"]);number(v["free_bytes"])
    exact(d["gpu"],{"adapters","nvidia","note"});string(d["gpu"]["note"])
    for k in ("adapters","nvidia"):
        if not isinstance(d["gpu"][k],list):raise ValueError("Invalid GPU list")
        for v in d["gpu"][k]:
            exact(v,{"model","driver","vram_bytes"});string(v["model"]);string(v["driver"]);number(v["vram_bytes"])
    exact(d["tools_on_path"],TOOLS)
    if any(type(x) is not bool for x in d["tools_on_path"].values()):raise ValueError("Invalid tool flags")
    if not isinstance(d["observations"],list):raise ValueError("Invalid observations")
    for v in d["observations"]:string(v)
    exact(d["execution"],EXEC)
    if any(v is not False for v in d["execution"].values()):raise ValueError("Audit must not authorize or execute tasks")
    return d

def load(p):
    if p.stat().st_size>1024*1024:raise ValueError("Report too large")
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("Duplicate JSON key")
            d[k]=v
        return d
    return validate(json.loads(p.read_text(encoding="utf-8-sig"),object_pairs_hook=unique))
def main():
    a=argparse.ArgumentParser();a.add_argument("report",type=Path);d=load(a.parse_args().report)
    print(json.dumps({"node":d["node"],"os":d["os"]["family"],"logical_cores":d["cpu"]["logical_cores"],
          "memory_bytes":d["memory"]["total_bytes"],"nvidia":d["gpu"]["nvidia"],
          "status":"format_valid_untrusted_inventory_only"},indent=2))
if __name__=="__main__":main()
