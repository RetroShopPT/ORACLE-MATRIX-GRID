#!/usr/bin/env python3
"""Windows read-only local inventory; no PowerShell or external packages."""
import argparse
import ctypes
import csv
import json
import os
import platform
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from validate_report import TOOLS, validate

def clean(value):
    if value is None:return None
    s=re.sub(r"[\x00-\x1f\x7f]","",str(value)).strip()[:160]
    return s or None

def reg_value(winreg,path,name):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path) as k:return winreg.QueryValueEx(k,name)[0]
    except OSError:return None

def memory_status(kernel):
    class Memory(ctypes.Structure):
        _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("total","available","page_total","page_avail","virtual_total","virtual_avail","extended")]
    m=Memory();m.length=ctypes.sizeof(m)
    if kernel.GlobalMemoryStatusEx(ctypes.byref(m)):return {"total_bytes":m.total,"available_bytes":m.available}
    return {"total_bytes":None,"available_bytes":None}

def disk_status(kernel):
    result=[];mask=kernel.GetLogicalDrives()
    for i in range(26):
        if not (mask & (1<<i)):continue
        root=chr(65+i)+":\\"
        if kernel.GetDriveTypeW(ctypes.c_wchar_p(root))!=3:continue
        available,total,free=(ctypes.c_ulonglong() for _ in range(3))
        if kernel.GetDiskFreeSpaceExW(ctypes.c_wchar_p(root),ctypes.byref(available),ctypes.byref(total),ctypes.byref(free)):
            result.append({"alias":f"disk-{len(result)+1}","total_bytes":total.value,"free_bytes":available.value})
    return result

def parse_nvidia(raw):
    rows=[]
    for row in csv.reader(raw.splitlines()):
        if len(row)!=3:continue
        try:
            model,mem,driver=map(str.strip,row)
            if not mem.isdigit():continue
            rows.append({"model":clean(model),"vram_bytes":int(mem)*1024**2,"driver":clean(driver)})
        except (ValueError,TypeError):continue
    return rows

def nvidia():
    paths=[]
    system=os.environ.get("SystemRoot")
    if system:paths.append(Path(system)/"System32"/"nvidia-smi.exe")
    for var in ("ProgramW6432","ProgramFiles"):
        if os.environ.get(var):paths.append(Path(os.environ[var])/"NVIDIA Corporation"/"NVSMI"/"nvidia-smi.exe")
    for exe in paths:
        if not exe.is_file():continue
        try:
            p=subprocess.run([str(exe),"--query-gpu=name,memory.total,driver_version","--format=csv,noheader,nounits"],
                capture_output=True,text=True,errors="replace",timeout=8,check=True)
            return parse_nvidia(p.stdout[:65536])
        except (OSError,subprocess.SubprocessError):return []
    return []

def tailscale_detected():
    for var in ("ProgramW6432","ProgramFiles","ProgramFiles(x86)"):
        root=os.environ.get(var)
        if root and (Path(root)/"Tailscale"/"tailscale.exe").is_file():return True
    return False

def assemble(label,os_info,cpu,memory,disks,nv,tools,tailscale,now=None):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,47}",label):raise ValueError("Invalid node alias")
    notes=["physical_cores_not_measured","cpu_utilization_not_measured","non_nvidia_gpu_not_measured",
           "tailscale_detected" if tailscale else "tailscale_not_detected"]
    report={"schema":"matrix-grid.node-audit.v1","collector":"windows-python-1.2.0","node":label,
            "observed_at":(now or datetime.now(timezone.utc)).isoformat(),
            "os":os_info,"cpu":cpu,"memory":memory,"storage":disks,
            "gpu":{"adapters":[],"nvidia":nv,"note":"NVIDIA query only; other GPUs not measured"},
            "tools_on_path":tools,"observations":notes,
            "execution":{"remote_execution":False,"network_requests":False,"benchmark_performed":False,"enrollment_performed":False}}
    return validate(report)

def inventory(label):
    if os.name!="nt":raise RuntimeError("Run this collector on Windows")
    import winreg
    kernel=ctypes.windll.kernel32
    base=r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
    version=platform.win32_ver()
    role=reg_value(winreg,base,"InstallationType")
    role="server" if role and "server" in str(role).lower() else "workstation" if role else "unknown"
    os_info={"family":"Windows","name":clean(reg_value(winreg,base,"ProductName")),
             "version":clean(version[1]),"build":clean(reg_value(winreg,base,"CurrentBuildNumber")),"role":role}
    cpu_base=r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
    model=clean(reg_value(winreg,cpu_base,"ProcessorNameString"))
    arch=(os.environ.get("PROCESSOR_ARCHITEW6432") or platform.machine()).lower()
    arch={"amd64":"x86_64","x86_64":"x86_64","x86":"x86","i386":"x86","arm64":"arm64","aarch64":"arm64"}.get(arch,"unknown")
    cpu={"architecture":arch,"models":[model] if model else [],"logical_cores":os.cpu_count(),
         "physical_cores":None,"utilization_percent":None}
    return assemble(label,os_info,cpu,memory_status(kernel),disk_status(kernel),nvidia(),
                    {t:bool(shutil.which(t+".exe")) for t in sorted(TOOLS)},tailscale_detected())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node",default="Windows-01")
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    try:
        d=inventory(args.node)
        out=args.out or Path.cwd()/("matrix-grid-"+d["node"]+"-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")+".json")
        if out.suffix.lower()!=".json":raise ValueError("Output must be JSON")
        with out.open("x",encoding="utf-8") as f:json.dump(d,f,indent=2,ensure_ascii=False);f.write("\n")
        print("Auditoria concluida. Relatorio guardado:",out.name)
        print("Envia apenas o ficheiro JSON ao chat ORACLE.")
    except (OSError,ValueError,RuntimeError) as e:parser.exit(2,"Auditoria nao concluida. "+str(e)+"\n")
if __name__=="__main__":main()
