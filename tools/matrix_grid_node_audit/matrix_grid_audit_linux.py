#!/usr/bin/env python3
"""Read-only, offline MATRIX GRID inventory for Ubuntu Desktop and Server."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import time

TOOLS = ("git","python","cmake","ninja","clang","gcc","cl","dotnet","quartus_sh","verilator","iverilog","ghdl","nvcc","nvidia-smi","docker","wsl")
LOCAL_FS = {"ext2","ext3","ext4","xfs","btrfs","zfs","f2fs","vfat","exfat","ntfs","ntfs3","overlay"}
ALIAS = re.compile(r"[A-Za-z][A-Za-z0-9-]{0,47}")
PROBLEMS = []

def read(path):
    try:
        return Path(path).read_text(errors="replace")[:2_000_000]
    except OSError:
        PROBLEMS.append("local_metric_unavailable")
        return ""

def clean(s):
    return re.sub(r"[\x00-\x1f\x7f]", "", s or "").strip()[:160] or None

def cpu_times():
    m = re.search(r"^cpu\s+([0-9 ]+)", read("/proc/stat"), re.M)
    if not m:
        return None
    vals = [int(x) for x in m[1].split()]
    if len(vals) < 4:
        return None
    # guest time is already counted in user/nice.
    return sum(vals[:8]), sum(vals[3:5])

def cpu_usage():
    a = cpu_times()
    time.sleep(.25)
    b = cpu_times()
    if not a or not b or b[0] <= a[0]:
        return None
    return round(max(0, min(100, 100*(1-(b[1]-a[1])/(b[0]-a[0])))), 1)

def inventory(label):
    if not ALIAS.fullmatch(label):
        raise ValueError("Use an alias such as Linux-01; no hostname or IP.")
    PROBLEMS.clear()
    osdata = {}
    for line in read("/etc/os-release").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            if key in {"PRETTY_NAME","VERSION_ID"}:
                osdata[key] = clean(value.strip('"'))
    cpu = read("/proc/cpuinfo")
    models = sorted(set(clean(s) for s in re.findall(r"^model name\s*:\s*(.+)$", cpu, re.M)) - {None})
    cores = set()
    for block in cpu.split("\n\n"):
        p = re.search(r"^physical id\s*:\s*(\d+)", block, re.M)
        c = re.search(r"^core id\s*:\s*(\d+)", block, re.M)
        if p and c:
            cores.add((p[1], c[1]))
    memory = dict(re.findall(r"^(MemTotal|MemAvailable):\s*(\d+)\s+kB", read("/proc/meminfo"), re.M))
    volumes, seen = [], set()
    for line in read("/proc/self/mountinfo").splitlines():
        try:
            left, right = line.split(" - ", 1)
            fields, fs = left.split(), right.split()[0]
            key, mountpoint = fields[2], fields[4]
            if fs not in LOCAL_FS or key in seen:
                continue
            mountpoint = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), mountpoint)
            # Never collect names or paths in the output.
            s=os.statvfs(mountpoint)
            seen.add(key)
            volumes.append({"alias": f"disk-{len(volumes)+1}", "total_bytes": s.f_blocks*s.f_frsize, "free_bytes": s.f_bavail*s.f_frsize})
        except (ValueError, IndexError, OSError):
            PROBLEMS.append("volume_unavailable")
    nv=[]
    exe=Path("/usr/bin/nvidia-smi")
    if exe.is_file():
        try:
            run=subprocess.run([str(exe),"--query-gpu=name,memory.total,driver_version","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=8,check=True)
            for line in run.stdout.splitlines():
                m=re.fullmatch(r"\s*(.+?),\s*(\d+),\s*([0-9.]+)\s*",line)
                if m:
                    nv.append({"model":clean(m[1]),"vram_bytes":int(m[2])*1024**2,"driver":m[3]})
        except (OSError,subprocess.SubprocessError):
            PROBLEMS.append("nvidia_unavailable")
    # PCI class/vendor/device codes are not serials or machine IDs.
    adapters=[]
    for p in Path("/sys/bus/pci/devices").glob("*"):
        try:
            if (p/"class").read_text().strip().startswith("0x03"):
                vendor=(p/"vendor").read_text().strip()
                device=(p/"device").read_text().strip()
                if re.fullmatch(r"0x[0-9a-f]{4}",vendor) and re.fullmatch(r"0x[0-9a-f]{4}",device):
                    adapters.append({"model":f"PCI vendor {vendor} device {device}", "driver":None, "vram_bytes":None})
        except OSError:
            continue
    tools={t:shutil.which(t) is not None for t in TOOLS}
    tools["python"]=tools["python"] or shutil.which("python3") is not None
    return {
        "schema":"matrix-grid.node-audit.v1","collector":"linux-python-1.0.0",
        "node":label,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),
        "os":{"family":"Linux","name":osdata.get("PRETTY_NAME"),"version":osdata.get("VERSION_ID"),"build":clean(platform.release()),"role":"unknown"},
        "cpu":{"architecture":platform.machine(),"models":models,"logical_cores":os.cpu_count(),"physical_cores":len(cores) or None,"utilization_percent":cpu_usage()},
        "memory":{"total_bytes":int(memory["MemTotal"])*1024 if "MemTotal" in memory else None,"available_bytes":int(memory["MemAvailable"])*1024 if "MemAvailable" in memory else None},
        "storage":volumes,
        "gpu":{"adapters":adapters,"nvidia":nv,"note":"VRAM only from NVIDIA query; other adapters unknown"},
        "tools_on_path":tools,"observations":sorted(set(PROBLEMS)),
        "execution":{"remote_execution":False,"network_requests":False,"benchmark_performed":False,"enrollment_performed":False}
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node",required=True)
    parser.add_argument("--output",type=Path)
    a=parser.parse_args()
    if platform.system()!="Linux":
        parser.error("Linux only")
    report=inventory(a.node)
    output=a.output or Path("matrix-grid-"+a.node+"-"+dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")+".json")
    if output.suffix.lower()!=".json":
        parser.error("Output must be .json")
    fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write("\n")
    print("Report saved:",output)

if __name__=="__main__":
    main()
