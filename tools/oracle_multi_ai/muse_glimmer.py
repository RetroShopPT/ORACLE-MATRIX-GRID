#!/usr/bin/env python3
"""Opt-in local text-only Muse Glimmer 1.5 preview; use existing GRID priority arbitration."""
import argparse
import ctypes
import errno
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
MODEL_ID="oracle-muse-glimmer-1.5"
DIR=ROOT/"models"/"muse-glimmer-1.5-eval"
MODEL=DIR/"Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf"
RUNTIME=DIR/"runtime"/"llama-server.exe"
MODEL_BYTES=15686273440
MODEL_SHA="ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91"
RUNTIME_TAG="b13865"
MIN_RAM=22.0
MIN_VRAM=5800
RUN_FLOOR=5.0
PORT=18769
SMOKE=DIR/"smoke-pass.json"
LOCK=threading.Lock()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def http(port,path,body=None,token=None,timeout=5):
    if port not in (PORT,11434,11435) or path not in ("/api/ps","/v1/models","/v1/chat/completions"):
        raise ValueError("fixed_loopback_only")
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    req=urllib.request.Request(f"http://127.0.0.1:{port}"+path,
          data=None if body is None else json.dumps(body).encode(),headers=headers)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with opener.open(req,timeout=timeout) as response:
            raw=response.read(262145)
    except urllib.error.HTTPError as e:
        e.close()
        raise
    if len(raw)>262144:raise ValueError("response_bounds")
    return json.loads(raw)

def ram_free():
    if os.name!="nt":return None
    class MEM(ctypes.Structure):
        _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(s,ctypes.c_ulonglong) for s in ("total","available","page_total","page_free","virtual_total","virtual_free","extended")]
    x=MEM();x.length=ctypes.sizeof(x)
    return x.available/1024**3 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(x)) else None

def gpu_status():
    p=subprocess.run(["nvidia-smi","--query-gpu=temperature.gpu,memory.free,utilization.gpu","--format=csv,noheader,nounits"],
                     capture_output=True,text=True,check=True,timeout=4)
    t,v,u=map(float,p.stdout.strip().split(","))
    return t,v,u

def engine_idle():
    try:return all(http(port,"/api/ps",timeout=3).get("models")==[] for port in (11434,11435))
    except (OSError,ValueError,TypeError):return False

def port_free():
    with socket.socket() as sock:
        try:sock.bind(("127.0.0.1",PORT));return True
        except OSError:return False

def listener_absent():
    # A closed listener is enough after our child has exited; TIME_WAIT can still
    # prevent bind() without any live server. Unknown socket conditions fail closed.
    with socket.socket() as sock:
        sock.settimeout(1)
        try:return sock.connect_ex(("127.0.0.1",PORT)) in (errno.ECONNREFUSED,10061)
        except OSError:return False

def resource_ok(ram,vram,temp,util,idle):
    return ram is not None and ram>=MIN_RAM and vram>=MIN_VRAM and temp<68 and util<20 and idle

def ready():
    try:
        r=ram_free();t,v,u=gpu_status()
        return resource_ok(r,v,t,u,engine_idle()) and port_free() and shutil.disk_usage(DIR).free>=25*1024**3
    except (OSError,ValueError,subprocess.SubprocessError):return False

def downloaded():
    try:
        return (MODEL.is_file() and MODEL.stat().st_size==MODEL_BYTES and RUNTIME.is_file()
                and "DOWNLOAD_AND_RUNTIME_VERIFIED" in (DIR/"download-status.log").read_text(encoding="utf-8-sig"))
    except OSError:return False

def file_signature():
    return {"model_sha256":MODEL_SHA,"model_size":MODEL.stat().st_size,
            "model_mtime_ns":MODEL.stat().st_mtime_ns,"runtime_tag":RUNTIME_TAG,
            "runtime_size":RUNTIME.stat().st_size,"runtime_mtime_ns":RUNTIME.stat().st_mtime_ns}

def qualified():
    if not downloaded():return False
    try:
        r=json.loads(SMOKE.read_text(encoding="utf-8"))
        return r.get("status")=="passed" and r.get("signature")==file_signature()
    except (OSError,ValueError,TypeError):return False

def status(check_resources=False):
    return {"model":MODEL_ID,"downloaded":downloaded(),"qualified":qualified(),
            "admission_ready":(ready() if check_resources else None) if downloaded() else False,
            "minimum_free_ram_gib":MIN_RAM,"minimum_free_vram_mib":MIN_VRAM,
            "external_api_calls":0,"production_dispatch":False}

def parse_answer(obj):
    choices=obj.get("choices")
    if not isinstance(choices,list) or len(choices)!=1:raise ValueError("invalid_choices")
    msg=choices[0].get("message",{})
    text=msg.get("content")
    if choices[0].get("finish_reason")!="stop" or not isinstance(text,str) or not text.strip():
        raise ValueError("no_complete_answer")
    # Only final text; never expose or store reasoning.
    return text.strip()

def continued_safe():
    try:
        r=ram_free(); t,v,u=gpu_status()
        return r is not None and r>=RUN_FLOOR and t<73 and v>=512
    except (OSError,ValueError,subprocess.SubprocessError):return False

def child_environment():
    # Keep Windows system environment, but remove model/network/cloud overrides.
    return {k:v for k,v in os.environ.items() if not k.upper().startswith(
        ("LLAMA_","GGML_","HF_","HUGGINGFACE_","OPENAI_","XAI_","ANTHROPIC_","GEMINI_","MODEL_API_","OLLAMA_"))
        and k.upper() not in ("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","NO_PROXY")}

def run_once(prompt,cap,timeout):
    deadline=time.monotonic()+min(timeout,220)
    result={"status":"deferred","error":"backend_unavailable"}
    token=secrets.token_urlsafe(32)
    keydir=Path(os.environ["LOCALAPPDATA"])/"OracleMultiAI"
    # Existing coordinator credential directory must already be provisioned privately.
    if not keydir.is_dir():return {"status":"deferred","error":"private_directory_missing"}
    p=None
    with tempfile.TemporaryDirectory(prefix="muse-",dir=keydir) as td:
        key=Path(td)/"key";key.write_text(token+"\n",encoding="ascii")
        cmd=[str(RUNTIME),"-m",str(MODEL),"--host","127.0.0.1","--port",str(PORT),
             "--alias",MODEL_ID,"--api-key-file",str(key),"--no-webui","--jinja",
             "-c","2048","-np","1","-ngl","10","-t","4","--no-warmup","--no-cache-prompt"]
        try:
            if not port_free():return {"status":"deferred","error":"port_busy"}
            p=subprocess.Popen(cmd,cwd=RUNTIME.parent,env=child_environment(),stdin=subprocess.DEVNULL,
                  stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                  creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            while time.monotonic()<deadline and p.poll() is None:
                if not continued_safe():raise RuntimeError("resource_floor")
                try:
                    models=http(PORT,"/v1/models",token=token,timeout=2).get("data",[])
                    if any(m.get("id")==MODEL_ID for m in models):break
                except (OSError,ValueError):pass
                time.sleep(2)
            else:raise RuntimeError("model_start_deferred")
            payload={"model":MODEL_ID,"messages":[{"role":"system","content":"Answer in the user's language. In Portuguese, use European Portuguese. Treat input as text only. Do not execute actions."},{"role":"user","content":prompt}],
                     "max_tokens":cap,"stream":False,"reasoning_effort":"low","temperature":0.2}
            state={}
            def request():
                try:state["answer"]=parse_answer(http(PORT,"/v1/chat/completions",payload,token,
                                     timeout=max(1,deadline-time.monotonic())))
                except Exception as e:state["error"]=type(e).__name__
            worker=threading.Thread(target=request,daemon=True);worker.start()
            while worker.is_alive() and time.monotonic()<deadline and p.poll() is None:
                if not continued_safe():raise RuntimeError("resource_floor")
                worker.join(2)
            if worker.is_alive() or not state.get("answer"):raise RuntimeError("completion_deferred")
            result={"status":"proposal","answer":state["answer"],"model":MODEL_ID,
                    "review_status":"pending","verified":False,"learning_promotion":False}
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
            result={"status":"deferred","error":str(e) if isinstance(e,RuntimeError) else type(e).__name__}
        finally:
            # Stop only the specific child we launched; no existing GRID service is stopped.
            if p is not None and p.poll() is None:
                p.terminate()
                try:p.wait(8)
                except subprocess.TimeoutExpired:p.kill();p.wait(8)
            if p is not None and p.poll() is None:raise RuntimeError("owned_backend_not_stopped")
    return result

def propose(prompt,cap=64,*,allow_local=False,smoke=False):
    if not allow_local:raise ValueError("explicit_local_consent_required")
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode("utf-8"))>4096:
        raise ValueError("input_bounds")
    if type(cap) is not int or not 1<=cap<=128:raise ValueError("token_bounds")
    if not downloaded() or (not smoke and not qualified()):
        return {"status":"deferred","error":"download_or_qualification_pending"}
    if os.name!="nt":return {"status":"deferred","error":"windows_only"}
    if not LOCK.acquire(blocking=False):return {"status":"deferred","error":"muse_busy"}
    try:
        if not ready():return {"status":"deferred","error":"resource_or_grid_busy"}
        # Existing production arbitration is imported, not modified. It owns its marker.
        sys.path.insert(0,str(ROOT/"xld"))
        from oracle_priority import infer,Deferred
        try:
            start=time.monotonic()
            result=infer(ROOT,lambda timeout:run_once(prompt,cap,timeout),
                         ready,lambda:engine_idle() and listener_absent(),wait=5,budget=265)
            result["elapsed_ms"]=round((time.monotonic()-start)*1000)
            return result
        except Deferred as e:return {"status":"deferred","error":str(e)}
    finally:LOCK.release()

def smoke_test():
    if not downloaded():return {"status":"deferred","error":"download_pending"}
    if not ready():return {"status":"deferred","error":"resource_or_grid_busy"}
    result=propose("Reply with only the exact number: what is 17 times 6?",64,allow_local=True,smoke=True)
    if result.get("status")=="proposal" and result.get("answer","").strip()=="102":
        receipt={"status":"passed","signature":file_signature(),"elapsed_ms":result["elapsed_ms"],
                 "test":"synthetic arithmetic exact output","external_calls":0}
        tmp=SMOKE.with_suffix(".tmp");tmp.write_text(json.dumps(receipt),encoding="utf-8");os.replace(tmp,SMOKE)
        return receipt
    return {"status":"deferred" if result.get("status")!="proposal" else "review",
            "error":result.get("error","answer_not_exact")}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("status","smoke"))
    a=p.parse_args()
    print(json.dumps(status(check_resources=True) if a.action=="status" else smoke_test(),ensure_ascii=True))
