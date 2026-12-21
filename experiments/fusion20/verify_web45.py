"""Windows-only isolated v45 numeric HTTP comparison; no inference/training."""
import argparse,hashlib,json,random,subprocess,sys,tempfile,time,threading,urllib.request,urllib.error,statistics,math
from pathlib import Path
from http.server import ThreadingHTTPServer
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
LAB=HERE.parent/"evolution-lab"
PREV=HERE.parent/"fusion20-web44"
sys.path[:0]=[str(LAB),str(PREV),str(ROOT/"olie53"),str(ROOT/"olie-technical-v21"),str(ROOT/"research-v4"),str(HERE.parent)]
from trace_tool import OPS,PATTERN,trace
from gateway_trace45 import parse,wrap
from gateway_trace44 import wrap as wrap44
from gateway20 import wrap as wrap20
from oracle_routing_v1 import fusion13
from operand_overlap import verified_batch
from guard import lock
import curriculum45 as cur
import oracle_auto_gateway as gw
import worker
from test_gateway_trace45 import question

def key(case):
    i,x,y=case
    if i in (0,2,3,4):x,y=sorted((x,y))
    elif i in (5,9):y=0
    elif i==6:x,y=x&0xffffff00,y&255
    elif i==7:x,y=x&0xffff0000,y&65535
    elif i==8:x,y=x&65535,0
    return i,x,y

def rowkey(q):
    c=parse(q)
    if c is not None:return key(c)
    for prefix in ("MC68000: ","M68K: ","ARM64: "):
        if q.startswith(prefix):q=q[len(prefix):];break
    m=PATTERN.fullmatch(q)
    if m:
        r,x,y,op=m.groups()
        if op in OPS[r] and max(int(x),int(y))<=0xffffffff:return key((OPS[r].index(op),int(x),int(y)))
    return None

def allowed():
    return not any((p/"PAUSE").exists() for p in (ROOT,ROOT/"olie53",ROOT/"olie-technical-v21",ROOT/"olie-specialist-c68k-arm64-v1",LAB,HERE)) and not any(p.exists() for p in (ROOT/"xld"/"oracle_inference_active.json",ROOT/"research-v4"/"TURBO_OFF"))

def require():
    if not allowed():raise RuntimeError("pause_or_interactive")

def reference(cases):
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        exe=Path(tmp)/"ref.exe"
        subprocess.run([worker.cc,"-std=c11","-Wall","-Werror",HERE/"reference.c","-o",exe],check=True,timeout=25)
        raw=subprocess.check_output([exe],input="".join("%d %d %d\n"%c for c in cases).encode(),timeout=8)
    out=raw.decode().splitlines()
    assert len(out)==len(cases)
    return out

def holdout(report):
    verified_batch(report,cur.batch)
    state=ROOT/"olie-specialist-c68k-arm64-v1"
    gens=set()
    for path in (state/"runs").glob("continuous-*/report.json"):
        try:r=json.loads(path.read_bytes())
        except (ValueError,OSError):continue
        if r.get("evaluation_scope")=="v45_translate" and r.get("domain")=="arm64":
            gens.add(r["curriculum_generation"])
    assert report["curriculum_generation"] in gens
    if len(gens)>4:raise RuntimeError("bank scan budget")
    scopes={};used=set()
    for g in sorted(gens):
        for k in range(300):
            if k%30==0:require()
            _,b=cur.batch(g,k,"arm64")
            for s,rows in b.items():
                stat=scopes.setdefault("v45_"+s,dict(rows=0,recognized=0))
                for r in rows:
                    stat["rows"]+=1
                    if r["family"]=="execute":
                        c=parse(r["prompt"])
                        assert c is not None
                        used.add(key(c));stat["recognized"]+=1
    practice=[]
    for d in ("arm64","m68k"):
        p=LAB/(d+"-practice.json")
        pack=json.loads(p.read_bytes());assert pack["practice_only"] and pack["domain"]==d
        for row in pack["rows"]:
            k=rowkey(row["prompt"]);assert k is not None
            used.add(k);practice.append(row)
    for path in (state/"curriculum42").glob("bank-*.jsonl"):
        for ix,line in enumerate(path.read_bytes().splitlines()):
            if ix%2000==0:require()
            r=json.loads(line)
            if r.get("domain") not in ("arm64","m68k"):continue
            stat=scopes.setdefault("v42_"+r["split"],dict(rows=0,recognized=0))
            stat["rows"]+=1
            k=rowkey(r["prompt"])
            if k is not None:used.add(k);stat["recognized"]+=1
    source=set(used);rng=random.Random(45261221);rows=[];cases=[]
    for i in range(10):
        for j in range(10):
            for _ in range(1000):
                c=(i,rng.getrandbits(32),rng.getrandbits(32))
                if key(c) not in used:break
            else:raise RuntimeError("disjoint input unavailable")
            used.add(key(c));cases.append(c);rows.append(question(*c,cpu=cur.CPUS[j%6]))
    assert len(set(map(key,cases)))==100 and not set(map(key,cases))&source
    expected=reference(cases)
    assert all(cur.result(*c)==int(v) for c,v in zip(cases,expected))
    return list(zip(rows,expected)),dict(generations=sorted(gens),source=scopes,practice_rows=len(practice),projected_overlap=0,
        holdout_sha256=hashlib.sha256(json.dumps(list(zip(rows,expected)),sort_keys=True).encode()).hexdigest())

def metrics(v):
    v=sorted(v)
    return {k:round(x*1000,3) for k,x in (("p50",statistics.median(v)),("p95",v[math.ceil(.95*len(v))-1]),("p99",v[math.ceil(.99*len(v))-1]))}

def run(report_path):
    if not __debug__:raise RuntimeError("assertions required")
    report=json.loads(report_path.read_bytes())
    assert report["evaluation_scope"]=="v45_translate" and report["domain"]=="arm64"
    worker.guard();require()
    # Do not compete with local scheduled cycles, training or other supervised experiments.
    deadline=time.monotonic()+70
    while True:
        require()
        cm=lock(ROOT/"xld"/"worker.lock")
        try:cm.__enter__();break
        except OSError:
            if time.monotonic()>=deadline:raise RuntimeError("worker_lock_timeout")
            time.sleep(.5)
    try:
        require();rows,overlap=holdout(report);require()
        return compare(rows,overlap,report)
    finally:cm.__exit__(None,None,None)

def compare(rows,overlap,report):
    original=gw.route
    gw.MODE="windows";gw.OWNER=""
    def blocked(*args,**kwargs):raise AssertionError("external or inference call")
    def fallback(*args):return "FALLBACK","test","stop"
    gw.req=gw.context=gw.web_answer=gw.identity=blocked
    gw.local_answer=fallback;gw.print=lambda *a,**kw:None
    enabled=True
    def admitted():return enabled and allowed()
    previous=wrap44(gw,admitted,fallback=wrap20(gw,admitted,fusion13.exact))
    candidate=wrap(gw,admitted,fallback=previous)
    server=ThreadingHTTPServer(("127.0.0.1",0),gw.Handler);gw.PORT=server.server_port
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def ask(q,stream,changes=None,headers=None):
        data=dict(model=gw.AUTO,messages=[dict(role="user",content=q)],stream=stream,max_tokens=256)
        if changes:data.update(changes)
        req=urllib.request.Request(f"http://127.0.0.1:{gw.PORT}/v1/chat/completions",
              json.dumps(data).encode(),{"Content-Type":"application/json",**(headers or {})})
        start=time.perf_counter()
        with opener.open(req,timeout=4) as resp:
            if not stream:
                j=json.load(resp)["choices"][0];assert j["finish_reason"]=="stop"
                return j["message"]["content"],time.perf_counter()-start,None
            parts=[];first=None;done=False;finish=None
            for line in resp:
                if line.strip()==b"data: [DONE]":done=True;break
                if line.startswith(b"data: "):
                    j=json.loads(line[6:])["choices"][0];s=j["delta"].get("content","")
                    if s and first is None:first=time.perf_counter()-start
                    if j.get("finish_reason") is not None:finish=j["finish_reason"]
                    parts.append(s)
            assert done and first is not None and finish=="stop"
            return "".join(parts),time.perf_counter()-start,first
    res={n:dict(correct=0,fallback=0,total=0,total_s=[],ttft_s=[]) for n in ("before","after")}
    try:
        for route in (previous,candidate):
            gw.route=route;ask(rows[0][0],False);ask(rows[0][0],True)
        for i,(q,want) in enumerate(rows):
            require()
            for stream in (False,True):
                paired=(("before",previous),("after",candidate))
                if (i+int(stream))%2:paired=paired[::-1]
                for n,route in paired:
                    gw.route=route;out,t,first=ask(q,stream);r=res[n]
                    r["correct"]+=out==want;r["fallback"]+=out=="FALLBACK";r["total"]+=1;r["total_s"].append(t)
                    if first is not None:r["ttft_s"].append(first)
        assert res["before"]["correct"]==0 and res["before"]["fallback"]==200
        assert res["after"]["correct"]==200 and res["after"]["fallback"]==0
        prior=[(f"O que significa a flag {f} no 68000?",fusion13.exact(f"O que significa a flag {f} no 68000?")["answer"]) for f in "XNZVC"]
        prior.append(("MC68000: ADD.B D1,D0. D0=255, D1=1. Carry bit C?","1"))
        for q,w in prior:
            for stream in (False,True):
                gw.route=previous;old=ask(q,stream)[0]
                gw.route=candidate;new=ask(q,stream)[0]
                assert old==new==w
        gw.route=candidate;q=rows[0][0];enabled=False
        assert ask(q,False)[0]=="FALLBACK";enabled=True
        variations=[{"messages":[dict(role="system",content="JSON"),dict(role="user",content=q)]},
                    {"messages":[dict(role="user",content=q)]*2},{"max_tokens":64},{"temperature":0},
                    {"messages":[dict(role="user",content=q,name="synthetic")]}]
        for c in variations:assert ask(q,False,c)[0]=="FALLBACK"
        for bad in (q+"\n",q+" explain",q.replace("Ignore flags.","Include flags."),question(0,2**32,1),
                    question(0,1,2).replace("add w0","sub w0")):
            assert ask(bad,False)[0]=="FALLBACK"
        try:ask(q,False,headers={"X-Forwarded-For":"192.0.2.1"})
        except urllib.error.HTTPError as e:assert e.code==403
        else:raise AssertionError("remote request admitted")
        require()
        for r in res.values():r["total_ms"]=metrics(r.pop("total_s"));r["ttft_ms"]=metrics(r.pop("ttft_s"))
        return dict(routes=res,overlap=overlap,reference_cases=100,prior_checks=12,controls=12,
            model_report_scores=report["scores"],scope="real isolated HTTP handler; fallback stub; no model evaluation; numeric execution only",
            practice_archived=False,promoted=False,training=False)
    finally:server.shutdown();server.server_close();thread.join(timeout=2);gw.route=original

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("report",type=Path);print(json.dumps(run(p.parse_args().report),sort_keys=True))
