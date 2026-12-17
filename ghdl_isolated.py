"""Pinned GHDL JIT release, isolated from Homebrew and project toolchains."""
import fcntl, hashlib, json, os, shutil, subprocess, tarfile, tempfile
from pathlib import Path
from orchestrator import ROOT, atomic
from mlx_runtime import HOME, sufficient
from olie import guardian
VERSION="6.1.0"
ASSET="ghdl-llvm-jit-6.1.0-macos26-aarch64.tar.gz"
SHA="5c6dc7097d70107a61101fd984a01f3d71d656d9eb25b0a6e0ed3c893e12e43e"
SIZE=38261226
TARGET=HOME/"ghdl-6.1.0"
def install():
    if TARGET.exists():return {"status":"existing_preserved"}
    if not sufficient(512*1024**2) or not guardian(True)["allowed"]:return {"status":"deferred"}
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        with tempfile.TemporaryDirectory(prefix="ghdl-",dir=HOME) as t:
            p=Path(t);archive=p/ASSET;stage=p/"stage";stage.mkdir()
            r=subprocess.run(["/usr/bin/curl","-fLsS","--max-time","60","--max-filesize",str(SIZE),"-o",str(archive),"https://github.com/ghdl/ghdl/releases/download/v"+VERSION+"/"+ASSET],capture_output=True,text=True,timeout=65)
            if r.returncode:return {"status":"download_failed","diagnostic":r.stderr[-500:]}
            if archive.stat().st_size!=SIZE or hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA:return {"status":"digest_mismatch"}
            if not sufficient(384*1024**2):return {"status":"deferred_disk"}
            with tarfile.open(archive) as tar:
                members=tar.getmembers()
                if len(members)>10000 or sum(m.size for m in members)>300*1024**2:return {"status":"archive_budget_exceeded"}
                tar.extractall(stage,filter="data")
            bins=[x for x in stage.rglob("ghdl") if x.is_file() and x.parent.name=="bin"]
            if len(bins)!=1:return {"status":"unexpected_layout"}
            binary=bins[0];base=binary.parent.parent
            r=subprocess.run([str(binary),"--version"],capture_output=True,text=True,timeout=15)
            if r.returncode:return {"status":"runtime_failed","diagnostic":r.stderr[-1000:]}
            if not sufficient(0) or not guardian(True)["allowed"]:return {"status":"deferred_after_probe"}
            base.rename(TARGET)
            d={"status":"installed_probe","version":VERSION,"sha256":SHA,"bytes":SIZE,"probe":r.stdout[:800],"isolated":True}
            atomic(HOME/"ghdl-install.json",json.dumps(d,indent=2)+"\n");return d
if __name__=="__main__":print(json.dumps(install(),indent=2))
