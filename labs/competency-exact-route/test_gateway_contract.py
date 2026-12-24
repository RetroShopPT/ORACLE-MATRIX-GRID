"""Reproduce the transport regression on a supplied Morpheus gateway.
Usage: python test_gateway_contract.py /path/to/research-v4
No model, RAG, web, or production endpoint is invoked. Synthetic fixtures only.
"""
import json
import statistics
import sys
import threading
import time
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
from exact_low_byte_route import PREFIX,wrap

def run(gw):
    # The real handler, validator and response serializer are used; only the
    # fallback is a sentinel. This is not an inference latency benchmark.
    old=gw.route
    gw.MODE="windows";gw.OWNER=""
    calls=[]
    def sentinel(b,q,n,handler=None,started=None):
        calls.append(q);return "FALLBACK","test","stop"
    gw.route=sentinel
    def forbidden(*args,**kwargs):raise AssertionError("unexpected external call")
    gw.req=gw.web_answer=gw.context=gw.identity=forbidden
    enabled=True
    wrapped=wrap(gw,lambda:enabled)
    server=ThreadingHTTPServer(("127.0.0.1",0),gw.Handler);gw.PORT=server.server_port
    threading.Thread(target=server.serve_forever,daemon=True).start()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def req(q,stream=False,headers=None,**extra):
        data=dict(model=gw.AUTO,messages=[dict(role="user",content=q)],max_tokens=16,stream=stream)
        data.update(extra)
        r=urllib.request.Request(f"http://127.0.0.1:{gw.PORT}/v1/chat/completions",
            json.dumps(data).encode(),{"Content-Type":"application/json",**(headers or {})})
        start=time.perf_counter();first=None
        with opener.open(r,timeout=4) as f:
            if not stream:
                c=json.load(f)["choices"][0]
                assert c["finish_reason"]=="stop"
                return c["message"]["content"],(time.perf_counter()-start)*1000,None
            parts=[];finish=None
            for line in f:
                if line.strip()==b"data: [DONE]":break
                if line.startswith(b"data: "):
                    c=json.loads(line[6:])["choices"][0];s=c["delta"].get("content","")
                    if s and first is None:first=(time.perf_counter()-start)*1000
                    parts.append(s)
                    if c.get("finish_reason"):finish=c["finish_reason"]
            else:raise AssertionError("missing DONE")
            assert finish=="stop" and first is not None
            return "".join(parts),(time.perf_counter()-start)*1000,first
    try:
        # Fixed public regression vectors, not the private frozen holdout.
        cases=[(PREFIX+literal+"?",str(word%256)) for word in (0,1,255,256,2**32-1)
               for literal in (str(word),f"0x{word:08X}")]
        times=[];ttft=[]
        for question,want in cases:
            for stream in (False,True):
                gw.route=sentinel;assert req(question,stream)[0]=="FALLBACK"
                gw.route=wrapped;got,elapsed,first=req(question,stream)
                assert got==want
                times.append(elapsed)
                if first is not None:ttft.append(first)
        assert len(calls)==20
        enabled=False;assert req(cases[0][0])[0]=="FALLBACK";enabled=True
        assert req(cases[0][0]+" Explain.")[0]=="FALLBACK"
        assert req(cases[0][0],temperature=0)[0]=="FALLBACK"
        assert req(cases[0][0],messages=[dict(role="system",content="JSON"),dict(role="user",content=cases[0][0])])[0]=="FALLBACK"
        try:req(cases[0][0],headers={"X-Forwarded-For":"192.0.2.1"})
        except urllib.error.HTTPError as e:assert e.code==403
        else:raise AssertionError("unauthorized")
        print(json.dumps(dict(eligible=20,controls=5,candidate_p50_ms=statistics.median(times),
              candidate_stream_ttft_p50_ms=statistics.median(ttft),baseline_is_sentinel=True)))
    finally:
        server.shutdown();server.server_close();gw.route=old
if __name__=="__main__":
    sys.path.insert(0,sys.argv[1])
    import oracle_auto_gateway as gw
    run(gw)
