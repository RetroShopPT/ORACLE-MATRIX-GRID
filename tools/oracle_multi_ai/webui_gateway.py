#!/usr/bin/env python3
"""Loopback-only OpenAI-compatible Oracle preview for an existing Open WebUI."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import threading
import time
import uuid
import coordinator as coord
import workflow_bridge as work
import muse_glimmer as muse
import onnx_semantic_router as onnx_route
import codex_bridge as codex
import claude_bridge as claude

HOST="127.0.0.1"
PORT=18768
MAX_BODY=32768
CODEX_STATUS_ID="oracle-codex-task-status"
CLAUDE_STATUS_ID="oracle-claude-task-status"
MODEL_ROLES={"oracle-grid-status":None,CODEX_STATUS_ID:None,CLAUDE_STATUS_ID:None,"oracle-local-general":"general",
             "oracle-local-code":"coding","oracle-local-knowledge":"knowledge"}
RUN_LOCK=threading.BoundedSemaphore(1)

def key_dir():
    # Windows profile directory; no credentials in repository or command arguments.
    return Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share"))/"OracleMultiAI"

def token_path(): return key_dir()/"webui-token.txt"

def initialize_token():
    p=token_path()
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if p.exists(): raise ValueError("token_exists; preserve existing credential")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="ascii") as f:f.write(secrets.token_urlsafe(32)+"\n")
    return p

def available_models():
    models=tuple(MODEL_ROLES)+("oracle-auto",)
    if muse.qualified(): models+=(muse.MODEL_ID,)
    if onnx_route.search_qualified(): models+=(onnx_route.SEARCH_ID,)
    return models

def list_models():
    return {"object":"list","data":[{"id":n,"object":"model","created":0,"owned_by":"oracle-local"} for n in available_models()]}

def status_message(summary):
    cfg=sum(summary["cloud_configured"].values())
    return ("[Oracle GRID — estado, resposta determinística, sem inferência]\n"
            f"GRID: {summary['grid_status']}; estado recente: {summary['fresh']}.\n"
            f"Router local: {summary['local_status']}; modelos reconhecidos: {summary['local_model_count']}.\n"
            f"APIs externas configuradas: {cfg}; chamadas externas: 0.\n"
            f"Fila M2 (estados agregados): {json.dumps(summary['queue_counts'],ensure_ascii=False)}.\n"
            f"ONNX pesquisa: {summary.get('onnx_search_qualified',False)}; ONNX intenção aprovada: {summary.get('onnx_intent_qualified',False)}; Glimmer aprovado: {summary.get('muse_qualified',False)}.\n"
            f"Codex ChatGPT — teste aprovado: {summary.get('codex_qualified',False)}.\n"
            f"Claude Code — autenticação confirmada: {summary.get('claude_plan_ready',False)}; teste de comunicação aprovado: {summary.get('claude_smoke_passed',False)}.\n"
            "As propostas de aprendizagem e alterações de produção continuam sujeitas a revisão.")

def parse_request(body):
    if not isinstance(body,dict) or body.get("model") not in available_models(): raise ValueError("unknown_model")
    if body.get("tools") or body.get("functions") or body.get("tool_choice") not in (None,"none"):
        raise ValueError("tools_not_supported")
    msgs=body.get("messages")
    if not isinstance(msgs,list) or not 1<=len(msgs)<=24: raise ValueError("message_bounds")
    lines=[]
    for msg in msgs:
        if not isinstance(msg,dict) or msg.get("role") not in ("system","user","assistant") or not isinstance(msg.get("content"),str):
            raise ValueError("text_only_messages")
        lines.append(msg["role"]+": "+msg["content"])
    prompt="\n".join(lines)
    # Status is deterministic and ignores all message text. Chat clients may
    # attach a long system prompt; accept only this fixed output within the
    # existing HTTP body bound, never forward context to inference or a tool.
    if body["model"] in ("oracle-grid-status",CODEX_STATUS_ID,CLAUDE_STATUS_ID):
        if len(prompt.encode("utf-8"))>MAX_BODY:raise ValueError("status_body_bounds")
        prompt="status"
    elif len(prompt.encode("utf-8"))>4096: raise ValueError("context_exceeds_4096_bytes")
    if body["model"] in (onnx_route.SEARCH_ID,"oracle-auto"):
        if msgs[-1]["role"]!="user":raise ValueError("last_message_must_be_user")
        if body["model"]==onnx_route.SEARCH_ID:
            prompt=msgs[-1]["content"]
            if not prompt.strip() or len(prompt)>345:raise ValueError("search_query_bounds")
    cap=body.get("max_tokens") or body.get("max_completion_tokens") or 64
    if type(cap) is not int or cap<1: raise ValueError("invalid_token_cap")
    return body["model"],prompt,min(cap,128),body.get("stream") is True

def respond(model,prompt,cap, status=coord.status,local=coord.local_proposal):
    if model==CODEX_STATUS_ID:return codex.message(codex.status())
    if model==CLAUDE_STATUS_ID:return claude.message(claude.status())
    if model==muse.MODEL_ID:
        proposal=muse.propose(prompt,cap,allow_local=True)
        if proposal.get("status")!="proposal": raise RuntimeError("muse_deferred")
        return proposal["answer"]
    if model==onnx_route.SEARCH_ID:
        result=onnx_route.search(prompt)
        return "[Oracle ONNX — pesquisa local de referências C++ (sem geração)]\n"+"\n".join(
            "- "+h["name"]+" ["+h["reference_id"]+"]" for h in result["hits"])
    if model=="oracle-auto":
        # The unqualified classifier cannot dispatch even a local model. Exact
        # status applies only to a single-turn request, otherwise use general.
        query=prompt.removeprefix("user: ") if prompt.startswith("user: ") and "\n" not in prompt else ""
        if query and onnx_route.exact_status(query):return status_message(work.safe_summary(status()))
        role="general"
    else:
        role=MODEL_ROLES[model]
        if role is None:return status_message(work.safe_summary(status()))
    proposal=local(prompt,role,cap,allow_local=True)
    if proposal.get("status")!="proposal":
        return "[Oracle local] Resposta adiada pelo router ("+str(proposal.get("error","deferred"))+"). Nenhuma API externa foi chamada."
    return proposal["answer"]

def payload(model,text,stream=False):
    cid="chatcmpl-oracle-"+uuid.uuid4().hex; created=int(time.time())
    if not stream:
        return {"id":cid,"object":"chat.completion","created":created,"model":model,
                "choices":[{"index":0,"message":{"role":"assistant","content":text},"finish_reason":"stop"}]}
    def chunk(delta,finish=None):
        return {"id":cid,"object":"chat.completion.chunk","created":created,"model":model,
                "choices":[{"index":0,"delta":delta,"finish_reason":finish}]}
    return [chunk({"role":"assistant"}),chunk({"content":text}),chunk({},"stop")]

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def setup(self):
        super().setup();self.connection.settimeout(8)
    def send_json(self,obj,status=200):
        b=json.dumps(obj,ensure_ascii=False).encode("utf-8")
        self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
    def check(self):
        supplied=self.headers.get("Authorization","")
        if not hmac.compare_digest(supplied.encode("utf-8"),("Bearer "+self.server.token).encode("utf-8")):
            self.send_json({"error":{"message":"Unauthorized","type":"authentication_error"}},401);return False
        return True
    def do_GET(self):
        if not self.check():return
        if self.path=="/v1/models": return self.send_json(list_models())
        if self.path=="/health":return self.send_json({"status":"ready","cloud_calls":False})
        return self.send_json({"error":{"message":"Not found"}},404)
    def do_POST(self):
        if not self.check():return
        if self.path!="/v1/chat/completions":return self.send_json({"error":{"message":"Not found"}},404)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=MAX_BODY:raise ValueError("body_bounds")
            model,prompt,cap,stream=parse_request(json.loads(self.rfile.read(n)))
        except (ValueError,TypeError,KeyError):
            return self.send_json({"error":{"message":"Invalid or unsupported request (text only, 4096-byte context)."}},400)
        if not RUN_LOCK.acquire(blocking=False):
            return self.send_json({"error":{"message":"Oracle busy; try later. No cloud fallback."}},429)
        try:
            text=respond(model,prompt,cap)
            result=payload(model,text,stream)
            if not stream:return self.send_json(result)
            # Buffered response in standard SSE format; no claim of incremental inference.
            body=("".join("data: "+json.dumps(x,ensure_ascii=False)+"\n\n" for x in result)+"data: [DONE]\n\n").encode("utf-8")
            self.send_response(200);self.send_header("Content-Type","text/event-stream; charset=utf-8");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            self.send_json({"error":{"message":"Local service deferred; no cloud fallback."}},503)
        finally: RUN_LOCK.release()

def serve():
    key=token_path().read_text(encoding="ascii").strip()
    if len(key)<32:raise ValueError("invalid_token")
    # Local-only socket; never alter firewall or expose network endpoints.
    with ThreadingHTTPServer((HOST,PORT),Handler) as server:
        server.token=key;server.serve_forever()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("init-token","serve"))
    a=p.parse_args()
    if a.action=="init-token": print("Token created locally: "+str(initialize_token())+" (value not displayed)")
    else:serve()
