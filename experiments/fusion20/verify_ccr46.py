"""Independent Musashi reference + isolated v46 HTTP route evaluation."""
import hashlib,json,math,random,statistics,subprocess,sys,tempfile,time,threading,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]; LAB=HERE.parent/"evolution-lab"
PRIOR=HERE.parent/"fusion20-web45-20261221"
sys.path.insert(0,str(PRIOR))
from verify_web45 import (require,allowed,metrics,cur,worker,gw,wrap44,wrap20,fusion13,lock)
from gateway_trace45 import wrap as wrap45
from gateway_ccr46 import FORMS,FLAGS,parse,question,ccr_trace,decompose,packed,wrap
from translate46 import TABLE,label as old_label
sys.path.insert(0,str(ROOT/"xld"))
from oracle_priority import training_blocked
TECH=ROOT/"olie-technical-v21"

HARNESS=r"""
#include "m68k.h"
#include <stdint.h>
#include <stdio.h>
static unsigned opcode;
unsigned m68k_read_memory_16(unsigned a){return a==0x100?opcode:a==6?0x100:0x4e71;}
unsigned m68k_read_memory_8(unsigned a){return (m68k_read_memory_16(a&~1u)>>((1-a%2)*8))&255;}
unsigned m68k_read_memory_32(unsigned a){return (m68k_read_memory_16(a)<<16)|m68k_read_memory_16(a+2);}
void m68k_write_memory_8(unsigned a,unsigned v){}
void m68k_write_memory_16(unsigned a,unsigned v){}
void m68k_write_memory_32(unsigned a,unsigned v){}
void m68k_write_memory_32_pd(unsigned a,unsigned v){}
int main(void){
 unsigned x,y,cc;
 m68k_init();m68k_set_cpu_type(M68K_CPU_TYPE_68000);m68k_pulse_reset();m68k_execute(1);
 while(scanf("%u %u %u %u",&opcode,&x,&y,&cc)==4){
  m68k_set_reg(M68K_REG_PC,0x100);
  m68k_set_reg(M68K_REG_SR,0x2000|cc);
  m68k_set_reg(M68K_REG_D0,x);m68k_set_reg(M68K_REG_D1,y);
  m68k_execute(1);
  if(m68k_get_reg(NULL,M68K_REG_PC)!=0x102 || m68k_get_reg(NULL,M68K_REG_D1)!=y)return 2;
  printf("%u\n",m68k_get_reg(NULL,M68K_REG_SR)&31);
 }
 return 0;
}
"""

def ready():return allowed() and not training_blocked(ROOT) and not (HERE/"PAUSE").exists()
def check():
    if not ready():raise RuntimeError("pause_or_priority")

def projection(label,x,y,cc):
    op,w,n=FORMS[label];m=(1<<w)-1;a=x&m;b=y&m
    if op in ("CLR","MOVEQ"):a=b=0
    elif op=="MOVE":a=0
    elif op=="EXT":a&=(1<<(w//2))-1;b=0
    elif op not in ("ADD","SUB","CMP","AND","OR","EOR","ADDX"):b=0
    if op in ("ADD","AND","OR","EOR","ADDX"):a,b=sorted((a,b))
    # CCR initial input projection: only the bits read/preserved by this instruction.
    keep=20 if op=="ADDX" else 16 if op in ("CMP","AND","OR","EOR","MOVE","NOT","CLR","TST","ROXR","ROXL","ROR","ROL","SWAP","EXT","MOVEQ") else 0
    return label,a,b,cc&keep

def existing():
    report=json.loads((TECH/"report46.json").read_bytes());raw=(TECH/"vectors46.json").read_bytes()
    if not report["ok"] or report["comparisons"]!=64000 or hashlib.sha256(raw).hexdigest()!=report["sha"]:
        raise ValueError("unverified old vectors")
    rows=json.loads(raw);assert len(rows)==12800
    assert {old_label(op) for op in TABLE}==set(FORMS)
    used=set()
    for op,x,y,cc,_,want in rows:
        l=old_label(op);used.add(projection(l,x,y,cc))
        assert packed(decompose(l,x,y,cc))==want
    return rows,used

def fresh(used):
    before=set(used);used=set(used);rng=random.Random(462612211105);cases=[];invariants=[]
    for op in TABLE:
        l=old_label(op)
        if FORMS[l][0] in ("CLR","MOVEQ"):
            invariants.extend((op,0x12345678,0xa5a5a5a5,cc) for cc in (0,16))
            continue
        for _ in range(4):
            for _ in range(2000):
                x,y,cc=rng.getrandbits(32),rng.getrandbits(32),rng.randrange(32)
                k=projection(l,x,y,cc)
                if k not in used:break
            else:raise RuntimeError("no disjoint input")
            used.add(k);cases.append((op,x,y,cc))
    keys={projection(old_label(op),x,y,cc) for op,x,y,cc in cases}
    assert len(keys)==len(cases)==384 and not keys&before and len(invariants)==8
    return cases,invariants

def musashi(cases):
    src=TECH/"lab46"/"musashi"
    files=sorted(p for p in src.rglob("*") if p.is_file() and len(p.relative_to(src).parts)<3 and p.parent in (src,src/"softfloat") and not p.name.startswith("."))
    data={str(p.relative_to(src)):p.read_bytes() for p in files}
    digest=hashlib.sha256(b"".join(n.encode()+hashlib.sha256(v).digest() for n,v in data.items())).hexdigest()
    if digest!="7e896a6ac33b2995d110c0d7af6966ffcf46c068baa230923044fa6673dd2bdf":raise ValueError("Musashi source not reviewed")
    cc=ROOT/"toolchains"/"llvm-mingw-20261215-ucrt-x86_64"/"bin"/"clang.exe"
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        w=Path(tmp);(w/"softfloat").mkdir()
        for name,value in data.items():(w/name).write_bytes(value)
        (w/"harness.c").write_text(HARNESS)
        def run(*cmd):
            check();return subprocess.check_output(cmd,cwd=w,timeout=45)
        run(cc,"m68kmake.c","-o","gen.exe");run(w/"gen.exe")
        run(cc,"harness.c","m68kcpu.c","m68kops.c","softfloat/softfloat.c","-o","diff.exe")
        check();raw=subprocess.check_output([w/"diff.exe"],input="".join("%d %d %d %d\n"%c for c in cases).encode(),timeout=15)
    vals=[int(s) for s in raw.splitlines()];assert len(vals)==len(cases)
    return vals

def probe():
    rows,used=existing();check()
    cases,invariants=fresh(used)
    vals=musashi(cases+invariants)
    for (op,x,y,cc),v in zip(cases+invariants,vals):
        l=old_label(op);assert ccr_trace(question(l,x,y,cc))["answer"]==str(v)
        for i,f in enumerate(FLAGS):assert ccr_trace(question(l,x,y,cc,f))["answer"]==str(v>>(4-i)&1)
    # First case from each non-invariant operation, full answer + one bit.
    qs=[]
    for i in range(0,len(cases),4):
        op,x,y,cc=cases[i];v=vals[i];l=old_label(op);j=(i//4)%5
        qs.extend([(question(l,x,y,cc),str(v)),(question(l,x,y,cc,FLAGS[j]),str(v>>(4-j)&1))])
    data=dict(rows=qs,novel_cases=len(cases),invariant_controls=len(invariants),old_vectors=len(rows),
              old_projected_keys=len(used),known_projected_hits=0,reference_cases=len(vals),
              component_checks=6*len(vals),scope="whole CCR and single bit; prior vector bank only for scoped exclusion")
    raw=json.dumps(data,sort_keys=True).encode()
    with (HERE/"probe.json").open("xb") as f:f.write(raw)
    return data,hashlib.sha256(raw).hexdigest()

def compare(data):
    original=gw.route;gw.MODE="windows";gw.OWNER=""
    count={"fallback":0};enabled=True
    def blocked(*a,**kw):raise AssertionError("external_or_model_call")
    def fallback(*a):count["fallback"]+=1;return "FALLBACK","test","stop"
    gw.req=gw.context=gw.web_answer=gw.identity=blocked
    gw.local_answer=fallback;gw.print=lambda *a,**kw:None
    def admitted():return enabled and ready()
    previous=wrap45(gw,admitted,fallback=wrap44(gw,admitted,fallback=wrap20(gw,admitted,fusion13.exact)))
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
            gw.route=route;ask(data["rows"][0][0],False);ask(data["rows"][0][0],True)
        count["fallback"]=0
        for i,(q,want) in enumerate(data["rows"]):
            check();stream=bool((i//2+i)%2)
            pair=(("before",previous),("after",candidate))
            if i%2:pair=pair[::-1]
            for n,route in pair:
                gw.route=route;out,t,first=ask(q,stream);r=res[n]
                r["correct"]+=out==want;r["fallback"]+=out=="FALLBACK";r["total"]+=1;r["total_s"].append(t)
                if first is not None:r["ttft_s"].append(first)
        assert res["before"]["correct"]==0 and res["before"]["fallback"]==192 and count["fallback"]==192
        assert res["after"]["correct"]==192 and res["after"]["fallback"]==0
        prior=[(f"O que significa a flag {f} no 68000?",fusion13.exact(f"O que significa a flag {f} no 68000?")["answer"]) for f in FLAGS]
        prior.extend([("MC68000: ADD.B D1,D0. D0=255, D1=1. Carry bit C?","1"),
            ("NEO68000 ADD.L D1,D0 (D0=w0, D1=w1). Ignore flags. w0=1, w1=2. After add w0,w0,w1 unsigned w0?","3")])
        for q,w in prior:
            for stream in (False,True):
                gw.route=previous;old=ask(q,stream)[0]
                gw.route=candidate;new=ask(q,stream)[0];assert old==new==w
        gw.route=candidate;q=data["rows"][0][0];enabled=False
        assert ask(q,False)[0]=="FALLBACK";enabled=True
        for c in ({"messages":[dict(role="system",content="JSON"),dict(role="user",content=q)]},
                  {"messages":[dict(role="user",content=q)]*2},{"max_tokens":64},{"temperature":0},
                  {"messages":[dict(role="user",content=q,name="synthetic")]}):
            assert ask(q,False,c)[0]=="FALLBACK"
        for bad in (q+"\n",q+" explain",question("ADD.B D1,D0",1,2,0,"P"),
                    question("ADD.B D1,D0",2**32,0,0),question("ADD.B D1,D0",1,2,32)):
            assert ask(bad,False)[0]=="FALLBACK"
        try:ask(q,False,headers={"X-Forwarded-For":"192.0.2.1"})
        except urllib.error.HTTPError as e:assert e.code==403
        else:raise AssertionError("remote request admitted")
        check()
        for r in res.values():r["total_ms"]=metrics(r.pop("total_s"));r["ttft_ms"]=metrics(r.pop("ttft_s"))
        return dict(routes=res,prior_checks=14,controls=12)
    finally:server.shutdown();server.server_close();thread.join(timeout=2);gw.route=original

def run():
    if not __debug__:raise RuntimeError("assertions required")
    require();worker.guard();deadline=time.monotonic()+80
    while True:
        check();cm=lock(ROOT/"xld"/"worker.lock")
        try:cm.__enter__();break
        except OSError:
            if time.monotonic()>=deadline:raise RuntimeError("worker_lock_timeout")
            time.sleep(.5)
    try:
        data,sha=probe();check()
        evidence={k:v for k,v in data.items() if k!="rows"}
        evidence.update(compare(data));evidence.update(probe_sha256=sha,training=False,promoted=False,practice_archived=False,
           latency_scope="isolated real HTTP handler, stub fallback, no model inference")
        with (HERE/"result.json").open("x",encoding="utf-8") as f:json.dump(evidence,f,sort_keys=True)
        return evidence
    finally:cm.__exit__(None,None,None)

if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
