#!/usr/bin/env python3
"""Authenticated one-way aggregate transfer. No shell, model requests, or production writes."""
import argparse, datetime as dt, hashlib, hmac, http.client, ipaddress, json, os, ssl, tempfile
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
MAX=16384
TAILNET=ipaddress.ip_network("100.64.0.0/10")
STATES={"queued","running","completed","failed","deferred","verified","cancelled","leased","expired","done","digest_verified","review_required"}
HEALTH={"operational","healthy","ready","degraded","unavailable","unknown","ok"}
BOOL={"fresh","onnx_search_qualified","onnx_intent_qualified","muse_downloaded","muse_qualified","production_dispatch"}
FIELDS=BOOL|{"schema","generated_at","grid_status","queue_counts","local_model_count","cloud_calls"}
OPTIONAL_BOOL={"codex_qualified","claude_installed","claude_plan_ready","claude_smoke_passed"}
def check_ip(x):
    addr=ipaddress.ip_address(x)
    if addr not in TAILNET:raise ValueError("tailnet_ipv4_required")
    return str(addr)
def validation(x,now=None):
    if not isinstance(x,dict) or not FIELDS<=set(x)<=FIELDS|OPTIONAL_BOOL or x["schema"]!="oracle-readonly-snapshot-v1" or x["grid_status"] not in HEALTH:raise ValueError("schema")
    if any(type(x[k]) is not bool for k in BOOL|(set(x)&OPTIONAL_BOOL)) or x["production_dispatch"] or type(x["cloud_calls"]) is not int or x["cloud_calls"]!=0:raise ValueError("safety_fields")
    if type(x["local_model_count"]) is not int or not 0<=x["local_model_count"]<=1000:raise ValueError("model_count")
    counts=x["queue_counts"]
    if not isinstance(counts,dict) or not set(counts)<=STATES or any(type(n) is not int or not 0<=n<=1000000000 for n in counts.values()):raise ValueError("counts")
    if not isinstance(x["generated_at"],str) or len(x["generated_at"])>40:raise ValueError("timestamp")
    stamp=dt.datetime.fromisoformat(x["generated_at"].replace("Z","+00:00"))
    if stamp.tzinfo is None:raise ValueError("naive_timestamp")
    age=((now or dt.datetime.now(dt.timezone.utc))-stamp).total_seconds()
    if not -30<=age<=300:raise ValueError("stale_or_future")
    return stamp
def accept_snapshot(path,x):
    stamp=validation(x)
    if path.is_symlink():raise ValueError("symlink")
    if path.exists():
        old=json.loads(path.read_text(encoding="utf-8"))
        if stamp<=dt.datetime.fromisoformat(old["generated_at"].replace("Z","+00:00")):raise ValueError("replay_or_older")
    data=json.dumps(x,ensure_ascii=True,separators=(",",":")).encode()
    if len(data)>MAX:raise ValueError("bounds")
    fd,tmp=tempfile.mkstemp(prefix=".oracle-snapshot-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.chmod(tmp,0o644);os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def server(d,cfg):
    bind=check_ip(cfg["bind"]);peer=check_ip(cfg["publisher"]);port=cfg["port"]
    if type(port) is not int or not 1024<=port<=65535:raise ValueError("port")
    target=Path(cfg["snapshot"]).absolute()
    if target.name!="oracle-snapshot.json" or target.parent.name!="oracle-autonomy-1.0" or target.parent.resolve()!=target.parent or target.is_symlink() or not target.parent.is_dir():raise ValueError("target")
    pin=(d/"client-sha256.txt").read_text(encoding="ascii").strip()
    if len(pin)!=64:raise ValueError("pin")
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(d/"server.pem",d/"server-key.pem");ctx.load_verify_locations(cafile=str(d/"ca.pem"));ctx.verify_mode=ssl.CERT_REQUIRED
    class S(HTTPServer):
        def get_request(self):
            sock,addr=super().get_request();sock.settimeout(5)
            try:
                if addr[0]!=peer:raise OSError("source_not_allowed")
                s=ctx.wrap_socket(sock,server_side=True)
                actual=hashlib.sha256(s.getpeercert(binary_form=True)).hexdigest()
                if not hmac.compare_digest(actual,pin):s.close();raise OSError("cert_pin")
                return s,addr
            except Exception:
                sock.close();raise OSError("authentication_rejected")
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send_json(self,status,obj):
            b=json.dumps(obj,ensure_ascii=True).encode();self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
        def do_GET(self):self.send_json(404,{"error":"only_snapshot_post"})
        def do_POST(self):
            if self.path!="/v1/snapshot":return self.send_json(404,{"error":"route"})
            try:
                if self.headers.get("Transfer-Encoding") is not None:raise ValueError("chunked")
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=MAX:raise ValueError("length")
                x=json.loads(self.rfile.read(n));accept_snapshot(target,x)
                self.send_json(200,{"accepted":True,"generated_at":x["generated_at"]})
                print("SNAPSHOT_ACCEPTED",x["generated_at"],flush=True)
            except (OSError,ValueError,TypeError,KeyError,OverflowError):
                self.send_json(400,{"error":"snapshot_rejected"})
    with S((bind,port),Handler) as s:
        print("PRIVATE_SNAPSHOT_RECEIVER_READY",flush=True);s.serve_forever()
def send(d,cfg,x,auth=True):
    host=check_ip(cfg["host"]);port=cfg["port"]
    if type(port) is not int or not 1024<=port<=65535:raise ValueError("port")
    ctx=ssl.create_default_context(cafile=str(d/"ca.pem"));ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    if auth:ctx.load_cert_chain(d/"client.pem",d/"client-key.pem")
    conn=http.client.HTTPSConnection(host,port,context=ctx,timeout=8)
    try:
        data=json.dumps(x,ensure_ascii=True,separators=(",",":")).encode()
        if len(data)>MAX:raise ValueError("bounds")
        conn.request("POST","/v1/snapshot",body=data,headers={"Content-Type":"application/json"})
        r=conn.getresponse();raw=r.read(1025)
        if len(raw)>1024:raise ValueError("reply_bounds")
        return r.status,json.loads(raw)
    finally:conn.close()
def publisher(d,cfg,negative=False):
    import snapshot_export,coordinator
    x=snapshot_export.snapshot(coordinator.status());validation(x)
    status,r=send(d,cfg,x)
    if status!=200 or r.get("accepted") is not True or r.get("generated_at")!=x["generated_at"]:raise RuntimeError("publish_failed")
    print("SNAPSHOT_PUBLISH_PASS",x["generated_at"],flush=True)
    if negative:
        s,_=send(d,cfg,x)
        if s!=400:raise RuntimeError("replay_accepted")
        bad=dict(x,private_prompt="forbidden")
        s,_=send(d,cfg,bad)
        if s!=400:raise RuntimeError("schema_accepted")
        try:
            send(d,cfg,x,auth=False)
        except (OSError,ssl.SSLError,http.client.HTTPException):pass
        else:raise RuntimeError("unauthenticated_accepted")
        print("MTLS_REPLAY_SCHEMA_AND_UNAUTHENTICATED_REJECTION_PASS",flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=("receive","publish","test"));p.add_argument("--dir",required=True);a=p.parse_args()
    d=Path(a.dir)
    cfg=json.loads((d/"transfer.json").read_text(encoding="utf-8"))
    if a.action=="receive":server(d,cfg)
    else:publisher(d,cfg,a.action=="test")
if __name__=="__main__":main()
