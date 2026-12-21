"""Exercise the actual local Web Handler in isolation, no inference or remote I/O."""
import argparse,hashlib,json,math,statistics,sys,threading,time,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from gateway_trace44 import wrap
from gateway20 import wrap as wrap_previous
# Reuse the independent compiler and disjoint-input generator from trace44.
from verify_trace44 import make_holdout,reference,verified_batch,operand_key,cur,worker,ROOT,HERE
sys.path.insert(0,str(ROOT/"research-v4"))
import oracle_auto_gateway as gw
from oracle_routing_v1 import fusion13

def allowed_now():
    return not any((p/"PAUSE").exists() for p in (ROOT,ROOT/"olie53",ROOT/"olie-technical-v21",
             ROOT/"olie-specialist-c68k-arm64-v1",HERE.parent/"evolution-lab",HERE)) and not any(
             p.exists() for p in (ROOT/"xld"/"oracle_inference_active.json", ROOT/"research-v4"/"TURBO_OFF"))

def metrics(values):
    ordered=sorted(values)
    return {"p50":round(statistics.median(ordered)*1000,3),
            "p95":round(ordered[math.ceil(.95*len(ordered))-1]*1000,3),
            "p99":round(ordered[math.ceil(.99*len(ordered))-1]*1000,3)}

def run(report_path):
    if not __debug__:raise RuntimeError("assertions required")
    worker.guard()
    if not allowed_now():raise RuntimeError("paused")
    report=json.loads(report_path.read_bytes())
    if report.get("evaluation_scope")!="v44_m68k" or report.get("prior_experimental") is not False:
        raise ValueError("fresh v44 adapter required")
    b=verified_batch(report,cur.batch)
    original_rows=[r for rows in b.values() for r in rows]
    prev,_=make_holdout(original_rows)
    rows,cases=make_holdout(original_rows+prev,seed=6102027)
    assert not {operand_key(r) for r in original_rows+prev}&{operand_key(r) for r in rows}
    answers=reference(cases)
    assert all(r["answer"]==a for r,a in zip(rows,answers))
    original=gw.route
    gw.MODE="windows";gw.OWNER=""
    count={"fallback":0}
    def blocked(*args,**kwargs):raise AssertionError("external or inference call")
    def fallback(*args):
        count["fallback"]+=1
        return "FALLBACK","test","stop"
    gw.req=gw.context=gw.web_answer=gw.identity=blocked
    gw.local_answer=fallback
    gw.print=lambda *args,**kwargs:None
    enabled=True
    def allowed():return enabled and allowed_now()
    previous=wrap_previous(gw,allowed,fusion13.exact)
    candidate=wrap(gw,allowed,fallback=previous)
    server=ThreadingHTTPServer(("127.0.0.1",0),gw.Handler)
    gw.PORT=server.server_port
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def ask(q,stream,changes=None,headers=None):
        data=dict(model=gw.AUTO,messages=[dict(role="user",content=q)],stream=stream,max_tokens=256)
        if changes:data.update(changes)
        req=urllib.request.Request(f"http://127.0.0.1:{gw.PORT}/v1/chat/completions",
                json.dumps(data).encode(),{"Content-Type":"application/json",**(headers or {})})
        start=time.perf_counter()
        with opener.open(req,timeout=4) as response:
            if not stream:
                j=json.load(response)["choices"][0]
                assert j["finish_reason"]=="stop"
                return j["message"]["content"],time.perf_counter()-start,None
            parts=[];first=None;done=False;finish=None
            for line in response:
                if line.strip()==b"data: [DONE]":done=True;break
                if line.startswith(b"data: "):
                    j=json.loads(line[6:])["choices"][0]
                    s=j["delta"].get("content","")
                    if s and first is None:first=time.perf_counter()-start
                    if j.get("finish_reason") is not None:finish=j["finish_reason"]
                    parts.append(s)
            assert done and first is not None and finish=="stop"
            return "".join(parts),time.perf_counter()-start,first
    def reject(q,code,changes=None,headers=None):
        try:ask(q,False,changes,headers)
        except urllib.error.HTTPError as e:assert e.code==code
        else:raise AssertionError("request should be rejected")
    results={name:dict(correct=0,fallback=0,total=0,total_s=[],ttft_s=[]) for name in ("before","after")}
    try:
        # Warm each route and alternate ordering for every paired request.
        for mode in (previous,candidate):
            gw.route=mode;ask(rows[0]["prompt"],False);ask(rows[0]["prompt"],True)
        count["fallback"]=0
        for i,row in enumerate(rows):
            if not allowed_now():raise RuntimeError("paused during benchmark")
            for stream in (False,True):
                pair=(("before",previous),("after",candidate))
                if (i+int(stream))%2:pair=pair[::-1]
                for name,mode in pair:
                    gw.route=mode
                    out,total,first=ask(row["prompt"],stream)
                    r=results[name]
                    r["correct"]+=out==row["answer"];r["fallback"]+=out=="FALLBACK";r["total"]+=1
                    r["total_s"].append(total)
                    if first is not None:r["ttft_s"].append(first)
        assert results["after"]["correct"]==200 and results["after"]["fallback"]==0
        assert results["before"]["correct"]==0 and results["before"]["fallback"]==200
        assert count["fallback"]==200
        # The previous verified flag route must still answer exactly.
        prior_correct=0
        for flag in "XNZVC":
            q=f"O que significa a flag {flag} no 68000?"
            want=fusion13.exact(q)["answer"]
            for stream in (False,True):
                gw.route=previous;old=ask(q,stream)[0]
                gw.route=candidate;new=ask(q,stream)[0]
                assert old==new==want
                prior_correct+=1
        gw.route=candidate;q=rows[0]["prompt"]
        enabled=False
        assert ask(q,False)[0]=="FALLBACK"
        enabled=True
        variations=[
            {"messages":[dict(role="system",content="JSON"),dict(role="user",content=q)]},
            {"messages":[dict(role="user",content=q)]*2},
            {"model":"ORACLE-FUSION-Auto"},{"max_tokens":64},{"temperature":0},
            {"messages":[dict(role="user",content=q,name="synthetic")]},
            {"messages":[dict(role="user",content=q+" explain")]},
        ]
        for change in variations:assert ask(q,False,change)[0]=="FALLBACK"
        for bad in (q+"\n","MC68000: ADD.B D1,D0. D0=4294967296, D1=1. Carry bit C?"):
            assert ask(bad,False)[0]=="FALLBACK"
        reject(q,403,headers={"X-Forwarded-For":"192.0.2.1"})
        reject(q,400,changes={"model":gw.EXPERT})
        reject(q,400,changes={"tools":[{"type":"function"}]})
        assert allowed_now()
        for r in results.values():
            r["total_ms"]=metrics(r.pop("total_s"));r["ttft_ms"]=metrics(r.pop("ttft_s"))
        return dict(routes=results,controls=13,previous_flag_regressions=0,previous_flag_checks=prior_correct,
            c_reference=len(cases),synthetic_inputs=len(rows),candidate_overlap=0,prior_experiment_overlap=0,
            holdout_sha256=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
            scope="isolated real HTTP handler, fallback stub, no model inference",
            training=False,promoted=False,practice_archived=False)
    finally:
        server.shutdown();server.server_close();thread.join(timeout=2);gw.route=original

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("report",type=Path)
    print(json.dumps(run(p.parse_args().report),sort_keys=True))
