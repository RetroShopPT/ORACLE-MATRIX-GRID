"""Install the pinned official Qwen3 4B GGUF locally; no PowerShell or service."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.request

NAME="Qwen3-4B-Q4_K_M.gguf"
REV="bc640142c66e1fdd12af0bd68f40445458f3869b"
SIZE=2497280256
SHA="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
URL=f"https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/{REV}/{NAME}"
FLOOR=25*1024**3
BUFFER=128*1024**2
CHUNK=1024**2

def disk_ok(path, incoming=0):
    return min(shutil.disk_usage(path).free,shutil.disk_usage(Path.home()).free)>=FLOOR+BUFFER+incoming
def valid(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=SIZE:return False
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(CHUNK),b""):h.update(chunk)
    return h.hexdigest()==SHA
def install(folder):
    folder=folder.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/NAME
    if target.exists() or target.is_symlink():
        if not valid(target):raise ValueError("Existing file preserved; hash or size differs")
        return {"status":"already_verified","file":NAME,"bytes":SIZE,"sha256":SHA,"revision":REV}
    if not disk_ok(folder,SIZE):raise ValueError("Insufficient disk space above 25 GiB reserve")
    # Staging uses a unique file; existing artifacts are not overwritten.
    fd,tmp=tempfile.mkstemp(prefix=".oracle-qwen4b-",suffix=".part",dir=folder)
    stage=Path(tmp); n=0; h=hashlib.sha256()
    try:
        req=urllib.request.Request(URL,headers={"User-Agent":"ORACLE-Matrix-Grid-Model-Installer/1.0"})
        with os.fdopen(fd,"wb") as out,urllib.request.urlopen(req,timeout=60) as response:
            if not response.geturl().startswith("https://"):raise ValueError("HTTPS required")
            while True:
                if not disk_ok(folder):raise ValueError("Disk protection reached")
                chunk=response.read(CHUNK)
                if not chunk:break
                n+=len(chunk)
                if n>SIZE:raise ValueError("Unexpected file size")
                h.update(chunk);out.write(chunk)
                if n//(64*CHUNK)!=(n-len(chunk))//(64*CHUNK):
                    print(f"{n/SIZE:.0%}",flush=True)
            out.flush();os.fsync(out.fileno())
        if n!=SIZE or h.hexdigest()!=SHA:raise ValueError("Integrity verification failed")
        if not disk_ok(folder):raise ValueError("Disk protection reached")
        # Hard-link admission is atomic and refuses an existing target.
        os.link(stage,target)
        return {"status":"downloaded_verified_not_benchmarked","file":NAME,"bytes":SIZE,"sha256":SHA,"revision":REV}
    finally:
        stage.unlink(missing_ok=True)
def main():
    if os.name!="nt":raise SystemExit("Run on authorized Windows server")
    import tkinter as tk
    from tkinter import filedialog
    root=tk.Tk();root.withdraw()
    path=filedialog.askdirectory(title="Choose local model storage directory")
    root.destroy()
    if not path:return
    folder=Path(path)
    if not folder.is_absolute() or str(folder).startswith("\\\\"):raise SystemExit("Choose a local Windows drive")
    if input("Install official Qwen3 4B (2.50 GB) on selected local drive? [S/N] ").strip().lower() not in ("s","y"):return
    try: print(json.dumps(install(folder),indent=2))
    except (OSError,ValueError) as e:raise SystemExit("Installation stopped: "+str(e))
if __name__=="__main__":main()
