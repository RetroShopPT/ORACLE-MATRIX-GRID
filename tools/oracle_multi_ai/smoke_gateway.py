#!/usr/bin/env python3
"""Authenticated synthetic HTTP smoke; no secrets or result text printed."""
import json
import secrets
import sys
import threading
import time
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
import webui_gateway as g

def smoke(base,key):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def req(path,body=None,auth=True):
        headers={"Content-Type":"application/json"}
        if auth:headers["Authorization"]="Bearer "+key
        with opener.open(urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers=headers),timeout=45) as r:
            return json.loads(r.read())
    try:req("/models",auth=False);raise AssertionError("unauthenticated accepted")
    except urllib.error.HTTPError as e:
        assert e.code==401;e.close()
    models={x["id"] for x in req("/models")["data"]}
    assert set(g.MODEL_ROLES)|{"oracle-auto","oracle-onnx-search"} <= models
    def ask(model,q):
        t=time.perf_counter()
        ans=req("/chat/completions",{"model":model,"messages":[{"role":"user","content":q}],"max_tokens":64})
        print(model,"HTTP 200",round((time.perf_counter()-t)*1000),"ms",flush=True)
        return ans["choices"][0]["message"]["content"]
    assert "sem infer" in ask("oracle-auto","estado do GRID")
    result=ask("oracle-onnx-search","stack and heap memory allocation")
    assert "sem geração" in result and 1<=result.count("\n- ")<=3
    print("SMOKE_PASSED; external_calls=0",flush=True)
if __name__=="__main__":
    if "--active" in sys.argv:
        smoke("http://127.0.0.1:18768/v1",g.token_path().read_text(encoding="ascii").strip())
    else:
        with ThreadingHTTPServer(("127.0.0.1",0),g.Handler) as server:
            server.token=secrets.token_urlsafe(32)
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            try:smoke("http://127.0.0.1:"+str(server.server_port)+"/v1",server.token)
            finally:server.shutdown();t.join()
