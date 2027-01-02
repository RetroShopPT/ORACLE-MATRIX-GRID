#!/usr/bin/env python3
"""Isolated test of the installed Open WebUI backend; never uses live data or admin credentials."""
import json, os, secrets, socket, subprocess, tempfile, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
import webui_gateway as gateway

ROOT=Path(__file__).resolve().parents[1]
WEBUI=ROOT/"open-webui"/"venv"/"Scripts"/"open-webui.exe"
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))

def request(base,path,body=None,token=None,timeout=10):
    h={"Content-Type":"application/json"}
    if token:h["Authorization"]="Bearer "+token
    req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers=h)
    with OPENER.open(req,timeout=timeout) as r:
        raw=r.read(1048577)
    if len(raw)>1048576:raise RuntimeError("response_bounds")
    return json.loads(raw)

def main():
    if not WEBUI.is_file():raise RuntimeError("installed_environment_missing")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="oracle-webui-smoke-",dir=ROOT/"open-webui") as temp, ThreadingHTTPServer(("127.0.0.1",0),gateway.Handler) as server:
        server.token=secrets.token_urlsafe(32)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        folder=Path(temp); (folder/"data").mkdir()
        # Separate app database, no live credentials or data, only a one-time loopback provider.
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(("OPENAI_","OLLAMA_","WEBUI_","RAG_","HF_","HUGGINGFACE_","ENABLE_","DATABASE_","REDIS_","OAUTH_","AUTH_","ANTHROPIC_","GROK_","XAI_","GEMINI_","AWS_","AZURE_","GOOGLE_")) and k.upper() not in ("DATA_DIR","HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","NO_PROXY","OFFLINE_MODE","PORT","HOST")}
        provider="http://127.0.0.1:"+str(server.server_port)+"/v1"
        env.update(DATA_DIR=str(folder/"data"),WEBUI_SECRET_KEY=secrets.token_urlsafe(32),
                   WEBUI_AUTH="true",ENABLE_SIGNUP="true",ENABLE_PERSISTENT_CONFIG="false",
                   ENABLE_OPENAI_API="true",OPENAI_API_BASE_URL=provider,OPENAI_API_BASE_URLS=provider,
                   OPENAI_API_KEY=server.token,OPENAI_API_KEYS=server.token,ENABLE_OLLAMA_API="false",
                   OFFLINE_MODE="true",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",
                   HF_HOME=str(folder/"hf"),ENABLE_WEB_SEARCH="false",ENABLE_RUNTIMES="false",
                   ENABLE_EVALUATION_ARENA_MODELS="false",RAG_EMBEDDING_MODEL_AUTO_UPDATE="false",
                   RAG_RERANKING_MODEL_AUTO_UPDATE="false",RAG_EMBEDDING_ENGINE="openai",
                   RAG_OPENAI_API_BASE_URL=provider,RAG_OPENAI_API_KEY=server.token,
                   ENABLE_VERSION_UPDATE_CHECK="false",ANONYMIZED_TELEMETRY="false",
                   NO_PROXY="127.0.0.1,localhost",SCARF_NO_ANALYTICS="true")
        base="http://127.0.0.1:"+str(port)
        handle=(folder/"child.log").open("wb");p=None;stage="start"
        try:
            p=subprocess.Popen([str(WEBUI),"serve","--host","127.0.0.1","--port",str(port)],cwd=folder,env=env,stdout=handle,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            deadline=time.monotonic()+120
            while time.monotonic()<deadline and p.poll() is None:
                try:
                    if request(base,"/health",timeout=2).get("status") in (True,"ok","healthy"):break
                except (OSError,ValueError):pass
                time.sleep(2)
            else:raise RuntimeError("startup_timeout")
            stage="signup"
            auth=request(base,"/api/v1/auths/signup",{"name":"Oracle isolated smoke","email":"oracle-smoke@example.invalid","password":secrets.token_urlsafe(32)},timeout=15)
            token=auth.get("token")
            if not isinstance(token,str) or not token:raise RuntimeError("signup_token_missing")
            stage="models"
            data=request(base,"/api/models",token=token,timeout=20)
            models={x.get("id") for x in data["data"]}
            expected={"oracle-grid-status","oracle-auto","oracle-onnx-search","oracle-codex-task-status","oracle-claude-task-status"}
            if not expected<=models:raise RuntimeError("model_listing_missing")
            print("OPEN_WEBUI_MODELS_PASS",flush=True)
            stage="status"
            for model,query,marker in (("oracle-claude-task-status","estado do Claude","sem infer"),("oracle-codex-task-status","estado do Codex","sem infer"),("oracle-grid-status","estado do GRID","sem infer"),("oracle-auto","estado do GRID","sem infer"),("oracle-onnx-search","stack and heap memory allocation","sem geração")):
                stage=model;t=time.perf_counter()
                obj=request(base,"/api/chat/completions",{"model":model,"messages":[{"role":"user","content":query}],"stream":False,"max_tokens":64},token=token,timeout=60)
                assert marker in obj["choices"][0]["message"]["content"]
                print(model,"WEBUI_API_PASS",round((time.perf_counter()-t)*1000),"ms",flush=True)
            print("ISOLATED_OPEN_WEBUI_PASS; live_data_untouched; external_calls=0",flush=True)
        except Exception as e:
            print("ISOLATED_OPEN_WEBUI_DEFERRED",stage,type(e).__name__,getattr(e,"code",""),"child_exit",p.poll() if p else None,flush=True)
            if stage=="start":
                handle.flush()
                try:
                    log=(folder/"child.log").read_text(encoding="utf-8",errors="replace")[-12000:]
                    for line in log.splitlines()[-25:]:
                        if any(v in line for v in ("Error","Exception","Traceback","ERROR","WARNING","failed","Failed")):
                            line=line.replace(server.token,"[redacted]").replace(env["WEBUI_SECRET_KEY"],"[redacted]")
                            print(line[:200],flush=True)
                except OSError:pass
            raise SystemExit(2)
        finally:
            if p is not None and p.poll() is None:
                p.terminate()
                try:p.wait(15)
                except subprocess.TimeoutExpired:p.kill();p.wait(10)
            handle.close()
            server.shutdown();thread.join()
if __name__=="__main__":main()
