#!/usr/bin/env python3
"""Read-only, explicitly requested connectivity check for a single Windows peer.
No address, hostname or user is printed. Not enrollment or worker validation."""
import ipaddress
import json
import subprocess
from pathlib import Path
TAILSCALE=Path("/Applications/Tailscale.app/Contents/MacOS/Tailscale")

def select_peer(status):
    peers=[p for p in (status.get("Peer") or {}).values() if p.get("OS")=="windows" and p.get("Online") is True]
    if len(peers)!=1:return len(peers),None
    for value in peers[0].get("TailscaleIPs") or []:
        try:
            ip=ipaddress.ip_address(value)
            if ip.version==4 and ip in ipaddress.ip_network("100.64.0.0/10"):return 1,str(ip)
        except ValueError:pass
    return 1,None

def summarize(count,output,code):
    lines=[line for line in output.splitlines() if "pong from" in line]
    return {"online_windows_peers":count,"replies":len(lines),"exit_code":code,
            "relay_observed":any("DERP(" in line for line in lines),
            "direct_observed":any(" via " in line and "DERP(" not in line for line in lines),
            "worker_validated":False,"enrollment_performed":False}

def probe():
    status=subprocess.run([str(TAILSCALE),"status","--json"],capture_output=True,check=True,timeout=8)
    if len(status.stdout)>2*1024*1024:raise ValueError("status too large")
    count,ip=select_peer(json.loads(status.stdout))
    if not ip:return {**summarize(count,"",None),"status":"no_unambiguous_online_windows_peer"}
    r=subprocess.run([str(TAILSCALE),"ping","--c","2","--timeout","4s","--until-direct=false",ip],
        capture_output=True,text=True,timeout=12)
    return {**summarize(count,r.stdout,r.returncode),"status":"diagnostic_only"}
if __name__=="__main__":
    try:print(json.dumps(probe(),indent=2))
    except (OSError,ValueError,subprocess.SubprocessError):raise SystemExit("Connectivity probe blocked")
