#!/usr/bin/env python3
"""Windows coordinator bridge: read-only GRID health, guarded local proposal, cloud readiness."""
import argparse
from contextlib import closing
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import socket
import sys
import tempfile
import urllib.request
import urllib.error
import oracle_multi_ai as multi
import muse_glimmer as muse
import onnx_semantic_router as onnx_route
import codex_bridge as codex
import claude_bridge as claude

VERSION = "1.4.0-alpha.5"
HERE = Path(__file__).resolve().parent
GRID = HERE.parent / "deploy" / "matrix-grid-m2"
LOCAL_ENDPOINT = "http://127.0.0.1:8766"
MAX_BYTES = 262144
FLOOR = 25 * 1024**3

def local_http(path, payload=None):
    if path not in ("/health", "/v1/chat"):
        raise ValueError("invalid_path")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), multi.NoRedirect())
    req = urllib.request.Request(LOCAL_ENDPOINT+path,
            data=None if payload is None else json.dumps(payload).encode(),
            headers={"Content-Type":"application/json"})
    with opener.open(req, timeout=5 if payload is None else 45) as response:
        raw = response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("oversized_response")
    return json.loads(raw)

def router_health(send=local_http):
    try:
        h=send("/health")
        return {"status":h.get("status","unknown"),"installed_models":len(h.get("models",[])),
                "roles_ready":sorted(k for k,v in h.get("roles",{}).items() if v),
                "production_dispatch":h.get("production_dispatch",False)}
    except Exception as exc:
        if isinstance(exc,urllib.error.HTTPError): exc.close()
        return {"status":"unavailable","error":type(exc).__name__}

def grid_health(root):
    try:
        with (root/"health.json").open("rb") as f: raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: raise ValueError("oversized_health")
        h=json.loads(raw)
        stamp=dt.datetime.fromisoformat(h["timestamp_utc"].replace("Z","+00:00"))
        age=(dt.datetime.now(dt.timezone.utc)-stamp).total_seconds()
        return {"status":h.get("status","unknown"),"timestamp_utc":h["timestamp_utc"],
                "fresh":0<=age<=900,"deployment":h.get("deployment"),
                "periodic_status":h.get("periodic_status")}
    except (OSError,ValueError,TypeError,KeyError) as exc:
        return {"status":"unavailable","error":type(exc).__name__}

def queue_summary(root):
    try:
        uri=(root/"queue.sqlite3").resolve().as_uri()+"?mode=ro"
        with closing(sqlite3.connect(uri,uri=True,timeout=1)) as conn:
            conn.execute("PRAGMA query_only=ON")
            rows=conn.execute("SELECT node,state,count(*) FROM jobs GROUP BY node,state ORDER BY node,state").fetchall()
        return {"status":"read_only","counts":[{"node":n,"state":s,"count":c} for n,s,c in rows]}
    except (OSError,sqlite3.Error) as exc:
        return {"status":"unavailable","error":type(exc).__name__}

def status(root=GRID,send=local_http):
    return {"version":VERSION,"coordinator":socket.gethostname(),"utc":dt.datetime.now(dt.timezone.utc).isoformat(),
            "grid":grid_health(root),"queue":queue_summary(root),"local_router":router_health(send),
            "cloud":multi.readiness()["provider_configuration"],"cloud_calls":"disabled_in_tick",
            "muse_glimmer":muse.status(),
            "onnx":{"search_qualified":onnx_route.search_qualified(),"intent_qualified":onnx_route.qualified(),"provider":"CPUExecutionProvider"},
            "codex":codex.status(),
            "claude_code":claude.status(),
            "openmaus":{"status":"evaluation_pending","automatic_install":False},
            "shift_ai":{"status":"manual_handoff","api_verified":False},
            "learning":"review_only","writes_to_grid":False}

def local_proposal(prompt,role="coding",max_tokens=64,*,allow_local=False,send=local_http):
    if not allow_local: raise ValueError("explicit_local_consent_required")
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode("utf-8"))>4096:
        raise ValueError("input_bounds")
    if role not in ("coding","software","planning","reasoning","general","knowledge","analysis"):
        raise ValueError("invalid_role")
    if type(max_tokens) is not int or not 1<=max_tokens<=128: raise ValueError("token_bounds")
    start=dt.datetime.now(dt.timezone.utc)
    result={"provider":"oracle_local","review_status":"pending","verified":False,"learning_promotion":False}
    try:
        response=send("/v1/chat",{"role":role,"prompt":prompt,"max_tokens":max_tokens})
        text=response.get("text")
        if response.get("status")!="completed" or not isinstance(text,str) or not text.strip():
            raise ValueError("no_complete_text")
        result.update(status="proposal",model=response.get("model"),answer=text,sha256=multi.digest(text))
    except urllib.error.HTTPError as exc:
        result.update(status="deferred",error="HTTP_"+str(exc.code)); exc.close()
    except Exception as exc:
        result.update(status="deferred",error=type(exc).__name__)
    result["elapsed_ms"]=round((dt.datetime.now(dt.timezone.utc)-start).total_seconds()*1000)
    return result

def hybrid(prompt,names,*,max_tokens=128,max_calls=2,allow_local=False,allow_cloud=False,
           reviewed_public=False,env=None,local_send=local_http,cloud_send=multi.transport):
    # Reject the complete plan before contacting any backend.
    if not allow_local: raise ValueError("explicit_local_consent_required")
    if max_tokens>128: raise ValueError("hybrid_token_bounds")
    multi.validate(prompt,names,max_tokens,allow_cloud,reviewed_public,max_calls)
    multi.configuration(names,os.environ if env is None else env)
    local=local_proposal(prompt,max_tokens=max_tokens,allow_local=True,send=local_send)
    other=multi.compare(prompt,names,max_tokens=max_tokens,max_calls=max_calls,allow_cloud=allow_cloud,
                        reviewed_public=reviewed_public,env=env,send=cloud_send)
    return {"version":VERSION,"task_sha256":multi.digest(prompt),
            "proposals":[local]+other["proposals"],"review_status":"pending",
            "verified":False,"learning_promotion":False}

def tick(root=GRID,report_dir=HERE,send=local_http):
    # No cloud, no inferencing, no mutation of the existing GRID or memory store.
    if shutil.disk_usage(report_dir).free < FLOOR: raise RuntimeError("disk_floor")
    result=status(root,send)
    path=report_dir/"latest-status.json"
    fd,tmp=tempfile.mkstemp(prefix=".status-",dir=report_dir)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(result,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return result

def main():
    if len(sys.argv)>1 and sys.argv[1]=="claude":
        sys.argv.pop(1)
        return claude.main()
    if len(sys.argv)>1 and sys.argv[1]=="compare":
        return multi.main(sys.argv[1:])
    parser=argparse.ArgumentParser(description=__doc__, epilog="Use compare --help for the opt-in cloud broker.")
    parser.add_argument("action",choices=("status","tick","local","hybrid"))
    parser.add_argument("--allow-local",action="store_true")
    parser.add_argument("--role",default="coding")
    parser.add_argument("--max-tokens",type=int,default=64)
    parser.add_argument("--providers",nargs="+",choices=multi.PROVIDERS)
    parser.add_argument("--max-calls",type=int,default=2)
    parser.add_argument("--allow-cloud",action="store_true")
    parser.add_argument("--reviewed-public",action="store_true")
    args=parser.parse_args()
    try:
        if args.action=="status": output=status()
        elif args.action=="tick": output=tick()
        else:
            if not args.allow_local: raise ValueError("explicit_local_consent_required")
            prompt=sys.stdin.buffer.read(4097).decode("utf-8")
            if args.action=="hybrid":
                output=hybrid(prompt,args.providers or [],max_tokens=args.max_tokens,max_calls=args.max_calls,
                              allow_local=True,allow_cloud=args.allow_cloud,reviewed_public=args.reviewed_public)
            else: output=local_proposal(prompt,args.role,args.max_tokens,allow_local=True)
        print(json.dumps(output,ensure_ascii=True,indent=2))
        return 2 if (args.action=="local" and output["status"]!="proposal") or (args.action=="hybrid" and any(p["status"]!="proposal" for p in output["proposals"])) else 0
    except (ValueError,RuntimeError,UnicodeError) as exc:
        print("Rejected: "+type(exc).__name__,file=sys.stderr);return 2

if __name__=="__main__":
    raise SystemExit(main())
