"""Local isolated Morpheus Handler benchmark. No production config changes.
Private evaluation input is never printed or exported. Native comparisons are
optional, sequential, JSON only, and use existing local inference admission.
"""
import argparse,datetime,hashlib,json,math,os,statistics,sys,threading,time
import urllib.request,urllib.error,urllib.parse
from pathlib import Path
from http.server import ThreadingHTTPServer
from exact_move_byte_route import wrap
from exact_low_byte_route import wrap as wrap_low,PREFIX
from move_byte import prompt,parse,solve
HERE=Path(__file__).parent

def stats(rows):
    a=sorted(r["ms"] for r in rows);tt=sorted(r["ttft_ms"] for r in rows if r["ttft_ms"] is not None)
    def p95(x):return round(x[max(0,math.ceil(.95*len(x))-1)],3) if x else None
    return dict(n=len(a),exact=sum(r["exact"] for r in rows),http_200=sum(r["status"]==200 for r in rows),
        stop=sum(r["finish"]=="stop" for r in rows),p50_ms=round(statistics.median(a),3) if a else None,p95_ms=p95(a),
        ttft_p50_ms=round(statistics.median(tt),3) if tt else None,ttft_p95_ms=p95(tt))
def save(p,obj):
    with p.open("x",encoding="utf-8") as f:json.dump(obj,f,indent=2);f.flush();os.fsync(f.fileno())
def run(root,manifest,native):
    sys.path[:0]=[str(root/"research-v4"),str(root/"oracle-fusion/fusion20-eval44"),str(root/"oracle-fusion")]
    import oracle_auto_gateway as gw
    from independent_eval44 import priority,worker,gate,lock,interactive_busy,Deferred
    from oracle_routing_v1 import bridge
    f=json.loads(manifest.read_bytes());rows=f["rows"];expected=f["expected"]
    assert f["admitted"] is False and f["overlap"]==0 and len(rows)==len(expected)==16
    assert hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()==f["sha256"]
    assert expected==[list(solve(*r)) for r in rows]
    if (HERE/"http-result.json").exists():raise ValueError("already evaluated")
    gw.MODE="windows";gw.OWNER=""
    original=gw.route;inner=gw.req
    routes=[];calls=[];enabled=True
    def guarded_req(url,body=None,timeout=10):
        u=urllib.parse.urlsplit(url)
        if u.scheme!="http" or u.hostname!="127.0.0.1" or u.port not in (8766,18765,18766):
            raise RuntimeError("shadow_nonlocal_fallback_blocked")
        r=inner(url,body,timeout)
        if u.port==8766:routes.append({k:r.get(k) for k in ("status","model","role","eval_count","seconds")})
        return r
    def sentinel(b,q,n,handler=None,started=None):
        calls.append(True);return "FALLBACK","test","stop"
    # Guard the same local-only native downstream routes as the earlier low-byte study.
    gw.req=guarded_req
    server=ThreadingHTTPServer(("127.0.0.1",0),gw.Handler);gw.PORT=server.server_port
    threading.Thread(target=server.serve_forever,daemon=True).start()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def payload(q,stream=False,**extra):
        return dict(model=gw.AUTO,messages=[dict(role="user",content=q)],max_tokens=24,stream=stream,**extra)
    def request(b,headers=None):
        req=urllib.request.Request(f"http://127.0.0.1:{gw.PORT}/v1/chat/completions",
            json.dumps(b).encode(),{"Content-Type":"application/json",**(headers or {})})
        start=time.perf_counter();first=None;parts=[];finish=None
        try:
            with opener.open(req,timeout=330) as r:
                if b.get("stream") is True:
                    for line in r:
                        if line.strip()==b"data: [DONE]":break
                        if line.startswith(b"data: "):
                            c=json.loads(line[6:])["choices"][0];s=c["delta"].get("content","")
                            if s and first is None:first=(time.perf_counter()-start)*1000
                            parts.append(s)
                            if c.get("finish_reason"):finish=c["finish_reason"]
                    else:raise AssertionError("missing SSE terminator")
                    content="".join(parts)
                else:
                    c=json.load(r)["choices"][0];content=c["message"]["content"];finish=c["finish_reason"]
                return dict(status=200,text=content,finish=finish,ms=(time.perf_counter()-start)*1000,ttft_ms=first)
        except urllib.error.HTTPError as e:
            return dict(status=e.code,text="",finish=None,ms=(time.perf_counter()-start)*1000,ttft_ms=None)
    def score(r,want):
        return dict(status=r["status"],exact=parse(r["text"])==tuple(want),finish=r["finish"],ms=r["ms"],ttft_ms=r["ttft_ms"])
    def preflight():
        worker.guard();priority(root)
        if interactive_busy(root):raise Deferred("interactive_telemetry_busy")
        try:
            with lock(root/"xld/worker.lock"):gate(root,time.monotonic(),True)
        except (OSError,ValueError,RuntimeError) as e:raise Deferred("worker_or_resource_gate_unavailable") from e
    result=dict(scope="isolated real Morpheus Handler; candidate transport, native JSON only if admitted",
         training=False,promoted=False,production_changed=False,holdout_sha256=f["sha256"],subset_indices=[0,7,15])
    base=[];paired=[];all_json=[];all_stream=[]
    try:
        prior=bridge.ask(None,None,"/project RetroShopPT/ORACLE-MATRIX-GRID@342990a4d42ebbe1f92c81210e6e1f67a280110e MOVE.B Qwen3 alternative rejected")
        result["oracle_prior"]=dict(status=prior["status"],route=prior["route"],weight_learning=False)
        # Compare route eligibility with original low-byte wrapper and sentinel.
        gw.route=sentinel;old=wrap_low(gw,lambda:enabled)
        gw.route=old;candidate=wrap(gw,lambda:enabled)
        for i,row in enumerate(rows):
            q=prompt(*row)
            for stream,target in ((False,all_json),(True,all_stream)):
                gw.route=old;assert request(payload(q,stream))["text"]=="FALLBACK"
                gw.route=candidate;before=len(calls);r=request(payload(q,stream))
                assert len(calls)==before and r["status"]==200 and parse(r["text"])==tuple(expected[i]) and r["finish"]=="stop"
                if stream:assert r["ttft_ms"] is not None
                target.append(score(r,expected[i]))
        result["sentinel_fallback_count"]=len(calls)
        q=prompt(*rows[0]);controls=0
        # The existing low-byte specialization must remain identical.
        b=payload(PREFIX+"256?");b["max_tokens"]=16
        gw.route=old;a=request(b);gw.route=candidate;c=request(b)
        assert a["status"]==c["status"]==200 and a["text"]==c["text"]=="0";controls+=1
        for b in (payload(q+" Explain."),payload(q.replace("MOVE.B","MOVE.W")),payload(q,temperature=0),
                  dict(payload(q),max_tokens=23),dict(payload(q),messages=[{"role":"system","content":"JSON"},*payload(q)["messages"]]),
                  payload(q.replace("CCR=0x"+f"{rows[0][2]:02X}","CCR=0x20"))):
            assert request(b)["text"]=="FALLBACK";controls+=1
        enabled=False;assert request(payload(q))["text"]=="FALLBACK";controls+=1;enabled=True
        assert request(payload(q),{"X-Forwarded-For":"192.0.2.1"})["status"]==403;controls+=1
        assert not routes
        result.update(candidate_json=stats(all_json),candidate_stream=stats(all_stream),http_controls=controls,sentinel_only_full_set=True)
        print(json.dumps({k:v for k,v in result.items()}),flush=True)
        if native:
            # Native router obtains its own worker lease; preflight only probes it.
            for i in result["subset_indices"]:
                try:
                    deadline=time.monotonic()+45
                    while True:
                        try:preflight();break
                        except Deferred as e:
                            if str(e)!="worker_or_resource_gate_unavailable" or time.monotonic()>=deadline:raise
                            time.sleep(.75)
                except (Deferred,OSError,RuntimeError) as e:
                    result["baseline_deferred"]=str(e);break
                q=prompt(*rows[i]);b=payload(q)
                assert not gw.web_intent(gw.web_resolve(q,b["messages"]))
                gw.route=original;before=len(routes);r=request(b)
                item=dict(i=i,**score(r,expected[i]),native_router=routes[-1] if len(routes)>before else None)
                base.append(item);save(HERE/f"native-{i}.json",item)
                if r["status"]!=200 or not item["native_router"] or item["native_router"]["status"]!="completed":
                    result["baseline_deferred"]="native_router_not_completed";break
                gw.route=candidate;v=score(request(b),expected[i]);assert v["status"]==200 and v["exact"] and v["finish"]=="stop"
                paired.append(v);save(HERE/f"paired-{i}.json",v)
                print(json.dumps(dict(pair=i,baseline=item,tool=v)),flush=True)
        result.update(baseline=stats(base),paired_candidate=stats(paired),baseline_rows=base,
               native_route_complete=len(base)==len(paired)==3 and all(r["native_router"] and r["native_router"]["status"]=="completed" for r in base),
               status="evaluated" if len(base)==len(paired)==3 else "partial_baseline")
    finally:
        server.shutdown();server.server_close();gw.route=original;gw.req=inner
        result["observed_at_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
        result["gateway_sha256"]=hashlib.sha256((root/"research-v4/oracle_auto_gateway.py").read_bytes()).hexdigest()
        save(HERE/"http-result.json",result)
        print(json.dumps({k:v for k,v in result.items() if k!="baseline_rows"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--native",action="store_true");a=p.parse_args()
    run(a.root,a.manifest,a.native)
