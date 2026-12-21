"""Stage pinned public corpus bytes for local review. Never trains or executes data."""
import argparse, datetime, fcntl, hashlib, json, os, re, shutil, subprocess
from pathlib import Path, PurePosixPath
from urllib.parse import quote

def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def validate_entry(source, entry):
    name, digest, size, split = entry
    p=PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or not p.parts or "\\" in name:
        raise ValueError("invalid path")
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+",source["id"]):
        raise ValueError("invalid source")
    if not re.fullmatch(r"[a-f0-9]{40}",source["revision"]) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("invalid pinned hash")
    if size is not None and (type(size) is not int or size < 0 or size > 600_000_000):
        raise ValueError("invalid size")
    return p

def matches(path,digest,size):
    return path.is_file() and (size is None or path.stat().st_size==size) and sha256(path)==digest

def stage(root, sources):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    records=[]
    with (root/"stage.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError("another staging run owns the lock")
        for source in sources:
            for entry in source["files"]:
                p=validate_entry(source,entry)
                name,digest,size,split=entry
                dest=root/"raw-quarantine"/source["id"].replace("/","--")/source["revision"]/p
                dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                record={"dataset":source["id"],"revision":source["revision"],"file":name,"split":split,"sha256":digest,"license":source["license"],"policy":source["policy"],"eligible_for_training":False}
                try:
                    if matches(dest,digest,size):
                        record["status"]="already_verified"
                    else:
                        if dest.exists(): raise ValueError("existing file fails pinned verification; preserve")
                        if shutil.disk_usage(root).free < 15*1024**3+(size or 0): raise OSError("disk reserve")
                        if (root/"PAUSE_STAGE").exists(): raise RuntimeError("paused")
                        tmp=dest.with_name(dest.name+".partial")
                        url="https://huggingface.co/datasets/"+source["id"]+"/resolve/"+source["revision"]+"/"+quote(name,safe="/")
                        subprocess.run(["curl","--fail","--location","--silent","--show-error","--retry","2","--connect-timeout","15","--max-time","360","--limit-rate","5M","--max-filesize",str(size or 1_000_000),"--output",str(tmp),url],check=True)
                        if not matches(tmp,digest,size): raise ValueError("download failed pinned verification")
                        os.replace(tmp,dest)
                        record["status"]="verified"
                    record["bytes"]=dest.stat().st_size
                except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as exc:
                    record.update(status="blocked",error_class=type(exc).__name__)
                records.append(record)
                print(json.dumps({k:v for k,v in record.items() if k not in ("sha256","policy")}),flush=True)
                result={"timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"records":records,"model_training":False}
                temp=root/"stage-result.json.tmp"
                temp.write_text(json.dumps(result,indent=2)+"\n")
                os.replace(temp,root/"stage-result.json")
    return 0 if all(r["status"] in ("verified","already_verified") for r in records) else 1

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--manifest",type=Path,required=True)
    args=parser.parse_args()
    os.umask(0o077)
    return stage(args.root,json.loads(args.manifest.read_text()))

if __name__=="__main__":
    raise SystemExit(main())
