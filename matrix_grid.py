"""MATRIX GRID M0: offline signed-work protocol and non-executing capability inventory.

This is NOT a network transport, remote worker daemon or CUDA implementation.
Only two fixed public-synthetic calculations are supported. Never execute commands.
"""
import argparse
import hashlib
import hmac
import json
import os
import platform
import re
import secrets
import time
import sys
from resource_policy import local_policy, placement, WORKLOADS

VERSION=1
MAX_MESSAGE=2048
MAX_TTL=300
SKEW=120
NODE_PATTERN=re.compile(r"[a-z][a-z0-9-]{0,47}\Z")
TASKS=frozenset(("sha256_text","xor_digest"))

class ProtocolError(ValueError):
    pass

def canonical(obj):
    try:
        return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
    except (TypeError,ValueError) as exc:
        raise ProtocolError("invalid envelope serialization") from exc

def key_guard(secret):
    if not isinstance(secret,bytes) or len(secret)<32:
        raise ProtocolError("32-byte minimum out-of-band secret required")

def check_task(task):
    if not isinstance(task,dict) or set(task)!={"kind","payload","data_class"}:
        raise ProtocolError("unexpected task fields")
    if task["kind"] not in TASKS or task["data_class"]!="public_synthetic":
        raise ProtocolError("unsupported or private task")
    payload=task["payload"]
    if not isinstance(payload,dict):raise ProtocolError("invalid payload")
    if task["kind"]=="sha256_text":
        if set(payload)!={"text"} or not isinstance(payload["text"],str) or not 1<=len(payload["text"])<=512:
            raise ProtocolError("invalid text payload")
        if len(payload["text"].encode("utf-8"))>1024:raise ProtocolError("text payload too large")
    else:
        if set(payload)!={"count"} or type(payload["count"]) is not int or not 1<=payload["count"]<=65536:
            raise ProtocolError("invalid vector count")

def inventory():
    # No guessing CUDA, RAM/VRAM or connectivity from CPU architecture or hostname.
    return {"protocol":VERSION,"platform":platform.system(),"architecture":platform.machine(),
            "logical_cores":os.cpu_count(),"gpu_model":None,"vram_bytes":None,"cuda_available":None,
            "ram_bytes":None,"reachable":None,"authorized_nodes":[],"network_enabled":False,
            "worker_mode":"offline_synthetic_only","mobile_policy":local_policy()}

def sign(secret,node,task,now=None,ttl=60,nonce=None):
    key_guard(secret);check_task(task)
    if not isinstance(node,str) or not NODE_PATTERN.fullmatch(node):raise ProtocolError("invalid node identifier")
    if type(ttl) is not int or not 1<=ttl<=MAX_TTL:raise ProtocolError("bad TTL")
    timestamp=int(time.time() if now is None else now)
    token=secrets.token_hex(16) if nonce is None else nonce
    if not isinstance(token,str) or not re.fullmatch(r"[0-9a-f]{32}",token):raise ProtocolError("invalid nonce")
    message={"version":VERSION,"node":node,"issued_at":timestamp,"expires_at":timestamp+ttl,
             "nonce":token,"task":task}
    mac=hmac.new(secret,canonical(message),hashlib.sha256).hexdigest()
    return {**message,"signature":mac}

def verify(secret,envelope,node,seen,now=None):
    key_guard(secret)
    if not isinstance(envelope,dict) or set(envelope)!={"version","node","issued_at","expires_at","nonce","task","signature"}:
        raise ProtocolError("invalid envelope fields")
    if len(canonical(envelope))>MAX_MESSAGE:raise ProtocolError("envelope over budget")
    if type(envelope["version"]) is not int or envelope["version"]!=VERSION:raise ProtocolError("protocol mismatch")
    if not isinstance(node,str) or not NODE_PATTERN.fullmatch(node) or envelope["node"]!=node:raise ProtocolError("node mismatch")
    if not isinstance(envelope["nonce"],str) or not re.fullmatch(r"[0-9a-f]{32}",envelope["nonce"]):raise ProtocolError("nonce invalid")
    if any(type(envelope[field]) is not int for field in ("issued_at","expires_at")):
        raise ProtocolError("bad timestamps")
    now=int(time.time() if now is None else now)
    if not (1<=envelope["expires_at"]-envelope["issued_at"]<=MAX_TTL and
            envelope["issued_at"]-SKEW<=now<=envelope["expires_at"]):
        raise ProtocolError("expired or future request")
    check_task(envelope["task"])
    signature=envelope["signature"]
    if not isinstance(signature,str) or not re.fullmatch(r"[0-9a-f]{64}",signature):raise ProtocolError("signature malformed")
    unsigned={key:value for key,value in envelope.items() if key!="signature"}
    expected=hmac.new(secret,canonical(unsigned),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature,expected):raise ProtocolError("authentication failed")
    if envelope["nonce"] in seen:raise ProtocolError("replayed request")
    if len(seen)>=1024:raise ProtocolError("replay cache capacity reached; fail closed")
    seen.add(envelope["nonce"])
    return envelope["task"]

def execute_synthetic(task):
    check_task(task)
    if task["kind"]=="sha256_text":
        return {"kind":task["kind"],"sha256":hashlib.sha256(task["payload"]["text"].encode()).hexdigest()}
    count=task["payload"]["count"]
    stream=bytes((index^(index>>8))&255 for index in range(count))
    return {"kind":task["kind"],"count":count,"sha256":hashlib.sha256(stream).hexdigest()}

def handle(secret,envelope,node,seen,now=None):
    task=verify(secret,envelope,node,seen,now)
    return {"protocol":VERSION,"node":node,"job_fingerprint":hashlib.sha256(canonical(envelope)).hexdigest(),
            "result":execute_synthetic(task),"operation":"fixed_calculation_only","remote_execution":False}

def self_test():
    secret=b"offline-only-experimental-test-secret-32-bytes"
    task={"kind":"xor_digest","payload":{"count":65536},"data_class":"public_synthetic"}
    env=sign(secret,"local-test",task,now=100000,nonce="01"*16)
    reply=handle(secret,env,"local-test",set(),now=100001)
    return {"status":"validated_offline" if reply["result"]["count"]==65536 else "failed",
            "protocol":VERSION,"mode":"local_synthetic_only","result_sha256":reply["result"]["sha256"],
            "has_remote_transport":False,"has_remote_workers":False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("inventory"); sub.add_parser("self-test")
    plan=sub.add_parser("plan"); plan.add_argument("--workload",choices=WORKLOADS,required=True); plan.add_argument("--capability"); plan.add_argument("--model"); plan.add_argument("--allow-mobile-fallback",action="store_true")
    args=parser.parse_args(argv)
    if args.command=="plan":
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536: parser.error("Observation input exceeds 64 KiB")
        try: result=placement(args.workload,json.loads(raw),args.capability,args.model,args.allow_mobile_fallback)
        except (ValueError,TypeError) as exc: parser.error(str(exc))
    else: result=inventory() if args.command=="inventory" else self_test()
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
