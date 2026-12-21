"""Install verified Ubuntu packages into a private, unprivileged prefix."""
import hashlib, json, os, re, shutil, subprocess
from pathlib import Path
import fcntl
root=Path(__file__).resolve().parent
env={**os.environ,"LC_ALL":"C"}
def run(args,cwd=None):
    return subprocess.check_output(args,cwd=cwd,env=env,text=True,stderr=subprocess.STDOUT,timeout=180)
with (root/"setup.lock").open("a") as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if shutil.disk_usage(root).free<27*1024**3:
        raise SystemExit("Protected disk reserve")
    results=[]
    for pkg in ["qemu-user","shellcheck","nats-server","libggml0","libllama0","llama.cpp-tools"]:
        version=re.search(r"Candidate: (\S+)",run(["apt-cache","policy",pkg])).group(1)
        if version=="(none)":raise RuntimeError("No candidate: "+pkg)
        meta=run(["apt-cache","show",pkg+"="+version])
        digest=re.search(r"(?m)^SHA256: ([0-9a-f]{64})$",meta).group(1)
        dest=root/"packages"/pkg
        dest.mkdir(exist_ok=True)
        existing=list(dest.glob("*.deb"))
        if not existing:
            print("Downloading "+pkg,flush=True)
            print(run(["apt-get","download",pkg+"="+version],dest).strip(),flush=True)
        files=list(dest.glob("*.deb"))
        if len(files)!=1:raise RuntimeError("Unexpected package files")
        f=files[0]
        with f.open("rb") as stream: actual=hashlib.file_digest(stream,"sha256").hexdigest()
        if actual!=digest:raise RuntimeError("SHA256 mismatch: "+pkg)
        run(["dpkg-deb","-x",str(f),str(root/"runtime")])
        results.append({"package":pkg,"version":version,"sha256":digest,"bytes":f.stat().st_size})
        print("Verified/extracted "+pkg,flush=True)
        (root/"reports"/"portable-packages.json").write_text(json.dumps(results,indent=2)+"\n")
    print("READY",flush=True)
