"""Paired local v45 model-vs-tool experiment. No production service or training."""
import gc,hashlib,json,os,random,sys,time,threading,urllib.request,urllib.error,statistics,math
from pathlib import Path
from http.server import ThreadingHTTPServer
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
LAB=HERE.parent/"evolution-lab"
PRIOR=HERE.parent/"fusion20-web45-20261221"
sys.path.insert(0,str(PRIOR))
from verify_web45 import (key,rowkey,reference,require,allowed,metrics,cur,worker,gw,question,
                          parse,wrap,wrap44,wrap20,fusion13,verified_batch,lock)
sys.path.insert(0,str(ROOT/"xld"))
from oracle_priority import training_blocked
from guard import gate,gpu,REV
from interactive_guard import interactive_busy
SEED=452612211005
SPLITS=("train","validation","test")
def digest(b):return hashlib.sha256(b).hexdigest()
def pack_index(directory):
    manifest=json.loads((directory/"manifest.json").read_bytes())
    used=set();count=0;numeric=0
    for s in SPLITS:
        raw=(directory/(s+".jsonl")).read_bytes()
        if digest(raw)!=manifest["split_sha256"][s]:raise ValueError("pack fingerprint")
        for line in raw.splitlines():
            row=json.loads(line);count+=1
            if row["family"]=="execute":
                c=parse(row["prompt"])
                if c is None:raise ValueError("unrecognized frozen numeric row")
                used.add(key(c));numeric+=1
            elif row["family"] not in ("select","translate"):raise ValueError("unknown frozen family")
    return used,count,numeric
def index(report):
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
    return used,scopes,gens,practice

def make_cases(used,seed,n):
    used=set(used);rng=random.Random(seed);cases=[];prompts=[]
    for i in range(10):
        for j in range(n):
            for _ in range(1000):
                c=(i,rng.getrandbits(32),rng.getrandbits(32))
                if key(c) not in used:break
            else:raise RuntimeError("no independent case")
            used.add(key(c));cases.append(c);prompts.append(question(*c,cpu=cur.CPUS[j%6]))
    return cases,prompts

def freeze(report):
    used,scopes,gens,practice=index(report)
    old,oldq=make_cases(used,45261221,10)
    old_expected=reference(old)
    prev=json.loads((PRIOR/"result.json").read_bytes())
    prior_hash=digest(json.dumps(list(zip(oldq,old_expected)),sort_keys=True).encode())
    if prior_hash!=prev["overlap"]["holdout_sha256"]:raise ValueError("prior probe changed")
    used.update(map(key,old))
    packs=HERE.parent/"fusion20-lineage"
    cnt=num=0
    for d in (packs/"group45-preregister-20261221-0505",packs/"checkpoint45-lab-20261221-0712"/"curriculum-20261221-0729"/"pack"):
        u,c,n=pack_index(d);used.update(u);cnt+=c;num+=n
    cases,qs=make_cases(used,SEED,2)
    assert len(set(map(key,cases)))==20 and not set(map(key,cases))&used
    want=reference(cases)
    assert all(cur.result(*c)==int(v) for c,v in zip(cases,want))
    rows=[dict(prompt=q,answer=a,stream=bool(i%2)) for i,(q,a) in enumerate(zip(qs,want))]
    data=dict(rows=rows,seed=SEED,model_revision=REV,max_new_tokens=16,temperature=0,
              overlap=dict(v45_generations=sorted(gens),source=scopes,practice_rows=len(practice),
                           prior_web_rows=100,prior_frozen_rows=cnt,prior_frozen_numeric=num,known_projected_hits=0),
              training=False,promoted=False)
    raw=json.dumps(data,sort_keys=True).encode()
    with (HERE/"probe.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return data,digest(raw)

def admission(wait=75):
    require();worker.guard();deadline=time.monotonic()+wait
    while True:
        require()
        if not training_blocked(ROOT):
            cm=lock(ROOT/"xld"/"worker.lock")
            try:cm.__enter__();return cm
            except OSError:pass
        if time.monotonic()>=deadline:raise RuntimeError("worker_lock_timeout")
        time.sleep(.5)

def score(text,expected,finish):
    return finish=="stop" and isinstance(text,str) and text.strip()==expected

def compare(probe,begin):
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig,StoppingCriteria,StoppingCriteriaList
    def priority():
        return allowed() and not training_blocked(ROOT) and time.monotonic()-begin<115
    def check(initial=False):
        if not priority():raise RuntimeError("priority_or_budget")
        reason=interactive_busy(ROOT)
        if reason:raise RuntimeError("interactive_busy")
        t,free,_=gpu()
        if t>=70 or free<(3500 if initial else 600):raise RuntimeError("gpu_gate")
        gate(ROOT,begin,initial)
        if not priority():raise RuntimeError("priority_changed")
    check(True)
    torch.manual_seed(261219);torch.set_num_threads(4);torch.cuda.set_per_process_memory_fraction(.80)
    modelpath=ROOT/"hf"/"hub"/"models--Qwen--Qwen2.5-Coder-1.5B-Instruct"/"snapshots"/REV
    if (modelpath/"model.safetensors").stat().st_size!=3087467144:raise RuntimeError("unexpected_model_artifact")
    t0=time.perf_counter()
    tok=AutoTokenizer.from_pretrained(modelpath,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(modelpath,local_files_only=True,trust_remote_code=False,
            use_safetensors=True,quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
              bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16),device_map={"":0},dtype=torch.float16)
    model.eval();model.config.use_cache=True
    load_ms=(time.perf_counter()-t0)*1000
    check()
    pad=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    calls={"baseline":0,"assisted":0};mode="baseline";abort=False
    def blocked(*a,**kw):raise AssertionError("external_or_production_call")
    class Stop(StoppingCriteria):
        def __call__(self,input_ids,scores,**kw):
            nonlocal abort
            if not priority():abort=True
            return abort
    def generate(q,messages):
        nonlocal abort
        if not priority():raise RuntimeError("priority_changed")
        calls[mode]+=1
        msg=[dict(role="system",content="Solve the trace. Output only an unsigned decimal integer."),dict(role="user",content=q)]
        x=tok.apply_chat_template(msg,tokenize=True,add_generation_prompt=True,return_tensors="pt").to("cuda")
        with torch.inference_mode():
            z=model.generate(x,attention_mask=torch.ones_like(x),do_sample=False,max_new_tokens=16,pad_token_id=pad,
                     stopping_criteria=StoppingCriteriaList([Stop()]))
        if abort:raise RuntimeError("priority_changed")
        new=z[0,x.shape[1]:]
        text=tok.decode(new,skip_special_tokens=True)
        return text,"isolated-model",("length" if len(new)>=16 and int(new[-1])!=tok.eos_token_id else "stop")
    original=gw.route
    gw.MODE="windows";gw.OWNER="";gw.req=gw.context=gw.web_answer=gw.identity=blocked
    gw.local_answer=generate;gw.print=lambda *a,**kw:None
    previous=wrap44(gw,priority,fallback=wrap20(gw,priority,fusion13.exact))
    candidate=wrap(gw,priority,fallback=previous)
    server=ThreadingHTTPServer(("127.0.0.1",0),gw.Handler);gw.PORT=server.server_port
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def ask(q,stream):
        data=dict(model=gw.AUTO,messages=[dict(role="user",content=q)],stream=stream,max_tokens=256)
        req=urllib.request.Request(f"http://127.0.0.1:{gw.PORT}/v1/chat/completions",
              json.dumps(data).encode(),{"Content-Type":"application/json"})
        start=time.perf_counter();finish=None;first=None;done=False;parts=[]
        try:
            with opener.open(req,timeout=18) as resp:
                if not stream:
                    row=json.load(resp)["choices"][0]
                    return row["message"]["content"],row["finish_reason"],time.perf_counter()-start,None
                for line in resp:
                    if line.strip()==b"data: [DONE]":done=True;break
                    if line.startswith(b"data: "):
                        j=json.loads(line[6:])["choices"][0];s=j["delta"].get("content","")
                        if s and first is None:first=time.perf_counter()-start
                        if j.get("finish_reason") is not None:finish=j["finish_reason"]
                        parts.append(s)
                if not done or first is None:raise RuntimeError("incomplete_sse")
                return "".join(parts),finish,time.perf_counter()-start,first
        except urllib.error.HTTPError as e:
            if abort or not priority():raise RuntimeError("priority_changed")
            return "",f"http_{e.code}",time.perf_counter()-start,None
    outcomes={n:[] for n in ("baseline","assisted")}
    try:
        # Warm-up separate from scored probe. No warm-up outputs retained.
        for mode,route in (("baseline",previous),("assisted",candidate)):
            check();gw.route=route;ask(question(0,1,2),True)
        calls={"baseline":0,"assisted":0}
        torch.cuda.reset_peak_memory_stats()
        for i,row in enumerate(probe["rows"]):
            check()
            pair=(("baseline",previous),("assisted",candidate))
            if i%2:pair=pair[::-1]
            for mode,route in pair:
                if not priority():raise RuntimeError("priority_changed")
                gw.route=route
                a,f,t,ttft=ask(row["prompt"],row["stream"])
                outcomes[mode].append(dict(correct=score(a,row["answer"],f),finish=f,total=t,ttft=ttft,stream=row["stream"]))
        check()
        res={}
        for n,rows in outcomes.items():
            res[n]=dict(total=len(rows),correct=sum(r["correct"] for r in rows),model_calls=calls[n],
                        failures=sum(r["finish"]!="stop" for r in rows),total_ms=metrics([r["total"] for r in rows]),
                        ttft_ms=metrics([r["ttft"] for r in rows if r["ttft"] is not None]) if any(r["ttft"] is not None for r in rows) else None)
        assert calls["baseline"]==20 and calls["assisted"]==0 and res["assisted"]["correct"]==20
        return dict(routes=res,gains=sum(not x["correct"] and y["correct"] for x,y in zip(outcomes["baseline"],outcomes["assisted"])),
                    regressions=sum(x["correct"] and not y["correct"] for x,y in zip(outcomes["baseline"],outcomes["assisted"])),
                    model_load_ms=round(load_ms,3),peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                    scope="isolated real HTTP handler, actual local NF4 base model fallback; buffered SSE; no production backend",
                    training=False,promoted=False,practice_archived=False)
    finally:
        server.shutdown();server.server_close();thread.join(timeout=2);gw.route=original
        del model;gc.collect();torch.cuda.empty_cache()

def run(report_path):
    if not __debug__:raise RuntimeError("assertions required")
    report=json.loads(report_path.read_bytes())
    cm=admission()
    try:
        probe,sha=freeze(report)
        assert digest((HERE/"probe.json").read_bytes())==sha
        result=dict(status="frozen",probe_sha256=sha,overlap=probe["overlap"])
        try:
            result.update(compare(probe,time.monotonic()));result["status"]="evaluated"
        except (RuntimeError,OSError) as exc:
            result.update(status="deferred",reason=type(exc).__name__+":"+str(exc)[:120])
        with (HERE/"result.json").open("x",encoding="utf-8") as f:json.dump(result,f,sort_keys=True);f.flush();os.fsync(f.fileno())
        return result
    finally:cm.__exit__(None,None,None)

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
