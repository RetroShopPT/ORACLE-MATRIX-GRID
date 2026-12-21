"""Guarded persistent Windows MATRIX GRID M2 supervisor (synthetic probes only).

Scheduled repeatedly under a limited Windows account. Maintains one private
mTLS/HMAC coordinator on an explicitly configured Tailscale IP. Does not
run arbitrary commands, model training, public listeners or new downloads.
"""
import datetime as dt
import json
import msvcrt
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from matrix_grid_m2 import endpoint,read_key,HEX

ROOT=Path(__file__).resolve().parent
PY=ROOT/"runtime"/"python.exe"
PKI=ROOT/"pki"
PORT=9443

def run_json(*args):
    p=subprocess.run([str(PY),"-B",*map(str,args)],cwd=ROOT,
                     capture_output=True,text=True,timeout=40,check=True)
    data=json.loads(p.stdout)
    if not isinstance(data,dict):raise RuntimeError("unexpected response")
    return data

def port_open(ip):
    try:
        with socket.create_connection((ip,PORT),timeout=2):return True
    except OSError:return False

def checked_endpoint():
    ip=endpoint((ROOT/"endpoint.txt").read_text(encoding="ascii").strip())
    expiration=dt.datetime.fromisoformat((ROOT/"cert_expires_utc.txt").read_text().strip())
    if expiration.tzinfo is None or expiration <= dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=14):
        raise RuntimeError("certificate renewal required")
    node_credentials()
    return ip

def node_credentials():
    """Only operator-enabled, unique identities may enter the existing coordinator."""
    identities=[("windows-01",PKI/"windows-01.hmac",PKI/"client.pin")]
    if (ROOT/"ENABLE_LINUX_01").is_file():
        identities.append(("linux-01",PKI/"linux-01.hmac",PKI/"linux-01.pin"))
    result=[]
    keys=set()
    pins=set()
    for node,key,pinfile in identities:
        pin=pinfile.read_text(encoding="ascii").strip()
        secret=read_key(key)
        if not HEX.fullmatch(pin) or pin in pins or secret in keys:
            raise RuntimeError("invalid or duplicate node identity")
        keys.add(secret);pins.add(pin)
        result.append((node,key,pin))
    return result

def ensure_server(ip):
    identities=node_credentials()
    if port_open(ip):return
    args=[str(PY),"-B",str(ROOT/"matrix_grid_m2.py"),"serve",
          "--db",str(ROOT/"queue.sqlite3"),"--bind",ip,"--port",str(PORT),
          "--cert",str(PKI/"server.pem"),"--tls-key",str(PKI/"server.key"),
          "--ca",str(PKI/"ca.pem")]
    for node,key,pin in identities:
        args.extend(["--node-key",node+"="+str(key),"--node-cert-pin",node+"="+pin])
    subprocess.Popen(args,cwd=ROOT,stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                     creationflags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP,
                     close_fds=True)
    for _ in range(24):
        if port_open(ip):return
        time.sleep(0.25)
    raise RuntimeError("private listener unavailable")

def worker_args(ip):
    return [ROOT/"matrix_grid_m2.py","worker","--server",ip,"--port",PORT,
            "--ca",PKI/"ca.pem","--node","windows-01",
            "--key",PKI/"windows-01.hmac","--work",ROOT,
            "--client-cert",PKI/"client.pem","--client-key",PKI/"client.key"]

def one_cycle(ip):
    worker=worker_args(ip)
    first=run_json(*worker)
    if first.get("status")=="resource_blocked":raise RuntimeError("resource gate")
    enrolled=[arg for node,_,_ in node_credentials() for arg in ("--enrolled",node)]
    report=run_json(ROOT/"grid_service_tick.py","--db",ROOT/"queue.sqlite3",
                    "--archive",ROOT/"archive.sqlite3",*enrolled,
                    "--enable-reviewed-cycle")
    if report.get("status")!="review_only":raise RuntimeError("admission blocked")
    verified=0
    for _ in range(2):
        result=run_json(*worker)
        if result.get("status")=="resource_blocked":raise RuntimeError("resource gate")
        if result.get("state")=="digest_verified":verified+=1
    return {"periodic_status":report["status"],"verified_in_tick":verified,
            "archived_in_tick":report.get("archive",{}).get("archived",0)}

def store_health(data):
    data["timestamp_utc"]=dt.datetime.now(dt.timezone.utc).isoformat()
    dest=ROOT/"health.json"
    temp=ROOT/"health.json.tmp"
    temp.write_text(json.dumps(data,sort_keys=True),encoding="utf-8")
    os.replace(temp,dest)

def main():
    lockfile=ROOT/"supervisor.lock"
    with lockfile.open("a+b") as f:
        f.seek(0,2)
        if not f.tell():f.write(b"0");f.flush()
        f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return 0
        try:
            if not (ROOT/"ENABLE_PROBES").is_file():
                store_health({"status":"paused","deployment":"synthetic_probes_only"})
                return 0
            ip=checked_endpoint()
            ensure_server(ip)
            result=one_cycle(ip)
            store_health({"status":"operational","deployment":"synthetic_probes_only",
                          "model_promotion":False,"private_transport":True,**result})
            print("MATRIX_GRID_M2_RUN_OK")
            return 0
        except Exception as exc:
            store_health({"status":"blocked","deployment":"synthetic_probes_only",
                          "error_class":type(exc).__name__})
            print("MATRIX_GRID_M2_FAIL_CLOSED")
            return 1
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

if __name__=="__main__":
    sys.exit(main())
