"""Isolated real NF4 recovery microbenchmark; synthetic token batches only.

Prepare freezes identity. Each phase is a separate process under the existing
XLD lock. No holdout, no adapter promotion, no production worker changes.
"""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import trial45 as old
import checkpoint45 as cp

TOTAL=4
POLICY={"steps":TOTAL,"split_at":2,"seed":261219,"batch":2,"length":32,
        "lr":.00005,"rank":4,"alpha":8,"dropout":0,"clip":1,
        "tokens":"100 + ((step*73 + row*37 + col*13) % 400); mask first 16",
        "retain":2,"quality_evaluation":False,"never_promote":True}

def atomic_json(path,obj):
    tmp=path.with_suffix(".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        json.dump(obj,f,sort_keys=True,allow_nan=False);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def fingerprint(root,rt):
    base=root/"hf/hub/models--Qwen--Qwen2.5-Coder-1.5B-Instruct/snapshots"/rt.rev
    names=("model.safetensors","config.json","tokenizer.json","tokenizer_config.json")
    return {"policy":POLICY,"revision":rt.rev,"base_files":{x:old.sha(base/x) for x in names},
            "sources":{x.name:old.sha(x) for x in (Path(__file__),Path(old.__file__),Path(cp.__file__))},
            "libraries":{x:importlib.metadata.version(x) for x in ("torch","transformers","peft","bitsandbytes")},
            "gpu":subprocess.check_output(["nvidia-smi","--query-gpu=name,driver_version","--format=csv,noheader"],text=True,timeout=8).strip()}

def tokens(step):
    return [[100+((step*73+r*37+c*13)%400) for c in range(32)] for r in range(2)]

def prune(root,latest):
    # Only remove older committed directories from this purpose-built run,
    # after confirming the latest payload survived writing.
    meta=json.loads((latest/"manifest.json").read_text())
    payload=latest/"state.pt"
    if cp.digest(payload)!=meta["payload_sha256"] or payload.stat().st_size!=meta["payload_bytes"]:
        raise ValueError("new checkpoint verification")
    names=sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink() and __import__("re").fullmatch(r"step-[0-9]{8}",p.name))
    if names[-1]!=latest:raise ValueError("cursor order")
    for p in names[:-2]:
        if any(x.is_symlink() or not x.is_file() for x in p.iterdir()) or {x.name for x in p.iterdir()}!={"manifest.json","state.pt"}:
            raise ValueError("unexpected checkpoint contents")
        shutil.rmtree(p)

def prepare(root,out):
    rt=old.Runtime(root);rt.priority()
    if out.exists():raise FileExistsError(out)
    out.mkdir()
    identity=fingerprint(root,rt)
    atomic_json(out/"protocol.json",identity)
    print(json.dumps({"protocol_sha256":old.sha(out/"protocol.json"),"status":"prepared"}))

def phase(root,out,want,mode):
    if mode not in ("baseline","interrupt","resume"):raise ValueError(mode)
    rt=old.Runtime(root)
    protocol=old.verified_json(out/"protocol.json",want)
    if protocol["policy"]!=POLICY:raise ValueError("policy mismatch")
    resultpath=out/(mode+".json")
    if resultpath.exists():raise FileExistsError(resultpath)
    if mode=="resume":
        before=json.loads((out/"interrupt.json").read_text())
        if before["status"]!="completed" or before["steps"]!=2:raise ValueError("incomplete interruption phase")
    result={"mode":mode,"status":"started","steps":0,"promoted":False,"test_opened":False}
    try:
        with rt.admission(30) as (info,began):
            if resultpath.exists():raise FileExistsError(resultpath)
            atomic_json(resultpath,result)
            result["admission"]=info
            engine=None
            try:
                if fingerprint(root,rt)!=protocol:raise ValueError("identity changed")
                rt.check(began)
                config={"base":{"revision":rt.rev},"evaluation":{"system_prompt":"unused"}}
                engine=old.LocalEngine(rt,began,config,out)
                torch=engine.torch
                random.seed(POLICY["seed"]);torch.manual_seed(POLICY["seed"])
                engine.m.train();engine.m.config.use_cache=False
                params=[p for p in engine.m.parameters() if p.requires_grad]
                opt=torch.optim.AdamW(params,lr=POLICY["lr"])
                cpdir=out/("baseline-final" if mode=="baseline" else "trajectory")
                losses=[];save_seconds=0.;start=time.monotonic()
                if mode=="resume":
                    losses=cp.restore(cpdir,protocol,engine.m,opt,TOTAL)
                    if len(losses)!=2:raise ValueError("expected cursor 2")
                    result["restored_steps"]=len(losses)
                target=2 if mode=="interrupt" else TOTAL
                for i in range(len(losses),target):
                    engine.check()
                    ids=torch.tensor(tokens(i),device="cuda")
                    labels=ids.clone();labels[:,:16]=-100
                    opt.zero_grad(set_to_none=True)
                    loss=engine.m(input_ids=ids,attention_mask=torch.ones_like(ids),labels=labels).loss
                    value=loss.item()
                    if not math.isfinite(value):raise ValueError("nonfinite loss")
                    loss.backward();torch.nn.utils.clip_grad_norm_(params,1.);opt.step()
                    losses.append(value)
                    del loss,ids,labels
                    if mode!="baseline":
                        t=time.monotonic();p=cp.save(cpdir,protocol,engine.m,opt,losses,TOTAL);prune(cpdir,p)
                        save_seconds+=time.monotonic()-t
                    result["steps"]=len(losses);atomic_json(resultpath,result)
                torch.cuda.synchronize()
                result["loop_seconds"]=time.monotonic()-start
                if mode=="baseline":cp.save(cpdir,protocol,engine.m,opt,losses,TOTAL)
                result.update(status="completed",checkpoint_seconds=save_seconds,losses=losses,
                    load_seconds=engine.load_seconds,checkpoint_bytes=sum(p.stat().st_size for p in cpdir.rglob("*") if p.is_file()),
                    peak_bytes=torch.cuda.max_memory_allocated())
            except old.Deferred as e:
                result.update(status="interrupted_resource",reason=str(e),sample=rt.last_sample)
            except Exception as e:
                result.update(status="failed",reason=type(e).__name__)
                raise
            finally:
                if engine is not None:engine.close()
                atomic_json(resultpath,result)
    except old.Deferred as e:
        result.update(status="deferred",reason=str(e))
        # Admission failure is not a started trial. No automatic replay.
        atomic_json(resultpath,result)
    print(json.dumps(result,sort_keys=True))

def compare(out):
    import torch
    for m in ("baseline","interrupt","resume"):
        if json.loads((out/(m+".json")).read_text())["status"]!="completed":raise ValueError("phase not complete")
    def load(name):
        p=out/name/"step-00000004"
        meta=json.loads((p/"manifest.json").read_text())
        if cp.digest(p/"state.pt")!=meta["payload_sha256"]:raise ValueError("integrity")
        return torch.load(p/"state.pt",map_location="cpu",weights_only=True)
    a,b=load("baseline-final"),load("trajectory")
    def equal(x,y):
        if isinstance(x,torch.Tensor):return isinstance(y,torch.Tensor) and torch.equal(x,y)
        if isinstance(x,dict):return x.keys()==y.keys() and all(equal(x[k],y[k]) for k in x)
        if isinstance(x,(list,tuple)):return len(x)==len(y) and all(equal(i,j) for i,j in zip(x,y))
        return x==y
    checks={k:equal(a[k],b[k]) for k in a}
    result={"exact":all(checks.values()),"checks":checks,"test_opened":False,"promoted":False}
    atomic_json(out/"comparison.json",result);print(json.dumps(result))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["prepare","baseline","interrupt","resume","compare"])
    p.add_argument("root",type=Path);p.add_argument("out",type=Path);p.add_argument("--sha")
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.root,a.out)
    elif a.mode=="compare":compare(a.out)
    else:phase(a.root,a.out,a.sha,a.mode)
