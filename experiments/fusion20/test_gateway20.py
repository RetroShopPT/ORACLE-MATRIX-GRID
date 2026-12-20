"""Windows loopback test. Uses local reviewed references, never invokes inference."""
import sys,json,time,statistics,threading,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
root=Path(__file__).resolve().parents[2]
sys.path.extend([str(root/"research-v4"),str(root/"oracle-fusion")])
import oracle_auto_gateway as gw
from oracle_routing_v1 import fusion13
from gateway20 import wrap
original=gw.route
gw.MODE="windows"
def blocked(*args,**kwargs):
    raise AssertionError("unexpected external call")
gw.req=gw.context=gw.web_answer=gw.identity=blocked
gw.local_answer=lambda *args: ("FALLBACK","test","stop")
gw.OWNER=""
enabled=True
def allowed():
    return enabled and not (root/"research-v4/TURBO_OFF").exists()
wrapped=wrap(gw,allowed,fusion13.exact)
server=ThreadingHTTPServer(("127.0.0.1",0),gw.Handler)
gw.PORT=server.server_port
threading.Thread(target=server.serve_forever,daemon=True).start()
def ask(q,stream,headers=None):
    data=dict(model=gw.AUTO,messages=[dict(role="user",content=q)],stream=stream,max_tokens=256)
    req=urllib.request.Request(f"http://127.0.0.1:{gw.PORT}/v1/chat/completions",
        json.dumps(data).encode(),{"Content-Type":"application/json",**(headers or {})})
    start=time.perf_counter()
    with urllib.request.urlopen(req,timeout=4) as response:
        if not stream:
            return json.load(response)["choices"][0]["message"]["content"],None
        parts=[];first=None
        for line in response:
            if line.strip()==b"data: [DONE]":break
            if line.startswith(b"data: "):
                text=json.loads(line[6:])["choices"][0]["delta"].get("content","")
                if text and first is None:first=time.perf_counter()-start
                parts.append(text)
        else:raise AssertionError("missing terminator")
        assert first is not None
        return "".join(parts),first
try:
    for mode in (original,wrapped):
        gw.route=mode
        times=[];hits=0
        for flag in "XNZVC":
            q=f"O que significa a flag {flag} no 68000?"
            for stream in (False,True):
                for i in range(3):
                    answer,ttft=ask(q,stream)
                    if answer==fusion13.exact(q)["answer"]:hits+=1
                    else:assert answer=="FALLBACK"
                    if ttft:times.append(ttft)
        print("matches",hits,"of 30; TTFT ms",round(statistics.median(times)*1000,3))
        if mode is wrapped:assert hits==30
    enabled=False
    assert ask(q,False)[0]=="FALLBACK"
    enabled=True
    assert ask(q+" Explica o contexto.",False)[0]=="FALLBACK"
    try:ask(q,False,{"X-Forwarded-For":"192.0.2.1"})
    except urllib.error.HTTPError as e:assert e.code==403
    else:raise AssertionError("unauthorized")
    for messages in ([dict(role="system",content="JSON"),dict(role="user",content=q)],
                     [dict(role="user",content=q)]*2):
        assert wrapped(dict(model=gw.AUTO,messages=messages),q,256)[0]=="FALLBACK"
    print("5 controls passed")
finally:
    server.shutdown()
    server.server_close()
