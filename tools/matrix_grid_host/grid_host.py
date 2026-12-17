#!/usr/bin/env python3
"""Mac coordinator preflight and local-only staging for MATRIX GRID M2.
Never starts a listener, enrolls peers or sends credentials."""
import argparse
import hashlib
import ipaddress
import json
import os
import platform
import secrets
import shutil
import ssl
import stat
import subprocess
from pathlib import Path

GIB=1024**3
MIN_FREE=25*GIB+32*1024**2
NODES=("windows-01","windows-02")
TAILSCALE=Path("/Applications/Tailscale.app/Contents/MacOS/Tailscale")
OPENSSL=Path("/usr/bin/openssl")

def local_tail():
    if not TAILSCALE.is_file():return {"running":False,"ip":None,"peer_count":None}
    try:
        p=subprocess.run([str(TAILSCALE),"status","--json"],capture_output=True,timeout=8,check=True)
        if len(p.stdout)>2*1024*1024:return {"running":False,"ip":None,"peer_count":None}
        return tail_fields(json.loads(p.stdout))
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):return {"running":False,"ip":None,"peer_count":None}

def tail_fields(d):
    ip=None
    for candidate in d.get("TailscaleIPs") or []:
        try:
            a=ipaddress.ip_address(candidate)
            if a.version==4 and a in ipaddress.ip_network("100.64.0.0/10"):
                ip=str(a);break
        except ValueError:pass
    running=d.get("BackendState")=="Running"
    return {"running":running,"ip":ip if running else None,"peer_count":len(d.get("Peer") or {})}

def private_dir(p):
    try:
        st=p.lstat()
        return stat.S_ISDIR(st.st_mode) and not st.st_mode & 0o077 and st.st_uid==os.getuid()
    except OSError:return False

def private_file(p):
    try:
        st=p.lstat()
        return stat.S_ISREG(st.st_mode) and not st.st_mode & 0o077 and st.st_uid==os.getuid()
    except OSError:return False

def existing_parent(path):
    p=path
    while not p.exists() and p!=p.parent:p=p.parent
    return p

def cert_valid(root):
    try:
        config=json.loads((root/"host.json").read_text())
        if config["schema"]!="matrix-grid.host.v1":return False
        for f in ("host.json","tls-key.pem","tls-cert.pem","ca-key.pem","ca-cert.pem","windows-01.key","windows-02.key"):
            if not private_file(root/f):return False
        for name in NODES:
            key=(root/(name+".key")).read_text().strip()
            if len(bytes.fromhex(key))!=32:return False
        if (root/"windows-01.key").read_bytes()==(root/"windows-02.key").read_bytes():return False
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(root/"tls-cert.pem",root/"tls-key.pem")
        ssl.create_default_context(cafile=str(root/"ca-cert.pem"))
        subprocess.run([str(OPENSSL),"verify","-CAfile",str(root/"ca-cert.pem"),str(root/"tls-cert.pem")],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8,check=True)
        return True
    except (OSError,ValueError,TypeError,KeyError,ssl.SSLError,subprocess.SubprocessError):return False

def doctor(root,tail=None,free=None):
    tail=local_tail() if tail is None else tail
    free=shutil.disk_usage(existing_parent(root)).free if free is None else free
    ready=private_dir(root) and cert_valid(root)
    match=False
    if ready:
        try:match=json.loads((root/"host.json").read_text())["bind"]==tail["ip"]
        except (OSError,ValueError,KeyError):pass
    return {"schema":"matrix-grid.host-doctor.v1","platform":platform.system(),
            "tailscale_running":tail["running"],"tailscale_ipv4_available":bool(tail["ip"]),
            "peer_count":tail["peer_count"],"free_gib":round(free/GIB,2),
            "storage_gate":free>MIN_FREE,"private_state_ready":ready,
            "certificate_bind_matches":match,"listener_started":False,
            "enrollment_performed":False,"remote_jobs_started":False,
            "status":"staged_not_enrolled" if ready and match else "awaiting_local_preparation"}

def write_new(path,data):
    if isinstance(data,str):data=data.encode("utf-8")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:f.write(data)

def prepare(root,tail=None,free=None,openssl=OPENSSL):
    tail=local_tail() if tail is None else tail
    free=shutil.disk_usage(existing_parent(root)).free if free is None else free
    if free<=MIN_FREE:raise ValueError("25 GiB reserve and preparation headroom required")
    if not tail["running"] or not tail["ip"]:raise ValueError("Tailscale not running with IPv4")
    a=ipaddress.ip_address(tail["ip"])
    if a.version!=4 or a not in ipaddress.ip_network("100.64.0.0/10"):raise ValueError("invalid private bind")
    if root.exists() or root.is_symlink():raise ValueError("state exists; no overwrite or key rotation")
    root.parent.mkdir(parents=True,exist_ok=True)
    root.mkdir(mode=0o700)
    # All generated secrets remain in private local state. No secrets printed.
    ca_conf=root/"ca.cnf"
    conf=root/"server.cnf"
    write_new(ca_conf,"[req]\nprompt=no\ndistinguished_name=dn\nx509_extensions=ext\n[dn]\nCN=ORACLE-MATRIX-GRID-PRIVATE-CA\n[ext]\nbasicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n")
    write_new(conf,"[req]\nprompt=no\ndistinguished_name=dn\nreq_extensions=ext\n[dn]\nCN=ORACLE-MATRIX-GRID\n[ext]\nsubjectAltName=IP:"+str(a)+"\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nbasicConstraints=critical,CA:FALSE\nsubjectKeyIdentifier=hash\n")
    old=os.umask(0o077)
    def run(args):
        subprocess.run([str(openssl),*args],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=25,check=True)
    try:
        run(["req","-x509","-newkey","rsa:3072","-nodes","-days","365","-config",str(ca_conf),
             "-keyout",str(root/"ca-key.pem"),"-out",str(root/"ca-cert.pem")])
        run(["req","-new","-newkey","rsa:3072","-nodes","-config",str(conf),
             "-keyout",str(root/"tls-key.pem"),"-out",str(root/"server.csr")])
        run(["x509","-req","-in",str(root/"server.csr"),"-CA",str(root/"ca-cert.pem"),
             "-CAkey",str(root/"ca-key.pem"),"-set_serial","0x"+secrets.token_hex(16),
             "-days","90","-extfile",str(conf),"-extensions","ext","-out",str(root/"tls-cert.pem")])
    finally:os.umask(old)
    for name in ("ca-key.pem","ca-cert.pem","tls-key.pem","tls-cert.pem"):os.chmod(root/name,0o600)
    for node in NODES:write_new(root/(node+".key"),secrets.token_hex(32)+"\n")
    write_new(root/"host.json",json.dumps({"schema":"matrix-grid.host.v1","bind":str(a),"port":9443,
              "nodes_planned":list(NODES),"enrolled":[],"listener_enabled":False},indent=2)+"\n")
    if not private_dir(root) or not cert_valid(root):raise ValueError("state incomplete; leave for local review")
    return doctor(root,tail,free)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["doctor","prepare"])
    parser.add_argument("--state-dir",type=Path,required=True)
    args=parser.parse_args()
    if platform.system()!="Darwin":parser.exit(2,"Mac host required\n")
    if not args.state_dir.is_absolute():parser.exit(2,"Use absolute private state path\n")
    try:
        info=prepare(args.state_dir) if args.command=="prepare" else doctor(args.state_dir)
        print(json.dumps(info,indent=2))
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        # Never include paths or secret material from external subprocesses.
        parser.exit(2,"Preparation blocked; inspect local state before retrying.\n")
if __name__=="__main__":main()
