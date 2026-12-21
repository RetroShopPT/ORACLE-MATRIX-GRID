"""Run against the existing Windows tree and C compiler; no model inference."""
import argparse, hashlib, json, random, statistics, subprocess, sys, tempfile, time
from pathlib import Path
from trace44 import batch44,trace44
from trace_tool import practice_batch,trace

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/"olie53"),str(ROOT/"olie-technical-v21"),str(HERE.parent),str(HERE.parent/"evolution-lab")]
import curriculum44 as cur
from operand_overlap import verified_batch,operand_key
import worker

def question(op,x,y):
    q,a=cur.lesson(op,x,y)
    return {"prompt":"MC68000: "+q,"answer":str(a)}

def make_holdout(candidate,seed=6102026):
    rng=random.Random(seed)
    used={operand_key(r) for r in candidate}
    if None in used:raise ValueError("unrecognized candidate")
    rows=[];cases=[]
    for op in range(10):
        count=0
        for _ in range(2000):
            x,y=rng.getrandbits(32),rng.getrandbits(32)
            item=question(op,x,y)
            k=operand_key(item)
            if k is None:raise ValueError("unrecognized holdout")
            if k in used:continue
            used.add(k);rows.append(item);cases.append((op,x,y));count+=1
            if count==10:break
        if count!=10:raise ValueError("cannot find disjoint input")
    return rows,cases

def reference(cases):
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        exe=Path(tmp)/"ref44.exe"
        subprocess.run([worker.cc,"-std=c11","-Wall","-Werror",HERE/"reference44.c","-o",exe],check=True,timeout=30)
        raw=subprocess.check_output([exe],input="".join("%d %d %d\n"%c for c in cases).encode(),timeout=8)
    values=raw.decode().splitlines()
    if len(values)!=len(cases):raise ValueError("C reference output count")
    return values

def route(fn,rows,allowed=lambda:True):
    t=time.perf_counter()
    result=[]
    for i in range(0,len(rows),32):
        result.extend(fn([r["prompt"] for r in rows[i:i+32]],allowed))
    return dict(correct=sum(a.get("answer")==b["answer"] for a,b in zip(result,rows)),
                unresolved=sum(r["status"]=="unresolved" for r in result),
                errors=sum(r["status"]=="error" for r in result),
                deferred=sum(r["status"]=="deferred" for r in result),total=len(rows),
                milliseconds=round((time.perf_counter()-t)*1000,3))

def run(report_path):
    if not __debug__:raise RuntimeError("assertions required")
    worker.guard()
    if (HERE.parent/"evolution-lab"/"PAUSE").exists() or (ROOT/"xld"/"oracle_inference_active.json").exists():raise RuntimeError("paused")
    report=json.loads(report_path.read_bytes())
    if report.get("evaluation_scope")!="v44_m68k" or report.get("prior_experimental") is not False:
        raise ValueError("need a fresh v44 adapter for scoped holdout")
    b=verified_batch(report,cur.batch)
    original=[r for rows in b.values() for r in rows]
    holdout,fresh=make_holdout(original)
    # Independent reference, including boundaries and reproducibly random cases.
    rng=random.Random(44)
    edges=(0,1,127,128,255,256,32767,32768,65535,65536,2147483648,4294967295)
    pairs=[(x,y) for x in edges for y in (0,1,127,128,255,65535,4294967295)]
    pairs += [(rng.getrandbits(32),rng.getrandbits(32)) for _ in range(128)]
    cases=fresh+[(op,x,y) for op in range(10) for x,y in pairs]
    expected=reference(cases)
    for (op,x,y),want in zip(cases,expected):
        row=question(op,x,y)
        assert row["answer"]==want
        assert trace44(row["prompt"])["answer"]==want
    before=route(practice_batch,holdout)
    after=route(batch44,holdout)
    assert before["errors"]==after["errors"]==0 and after["correct"]==100
    # Warmed, alternating paired observations; avoid attributing cold import to routing.
    old_ms=[];new_ms=[]
    for i in range(10):
        if i%2:
            new=route(batch44,holdout);old=route(practice_batch,holdout)
        else:
            old=route(practice_batch,holdout);new=route(batch44,holdout)
        assert old["correct"]==before["correct"] and new["correct"]==after["correct"]
        assert old["errors"]==new["errors"]==0
        old_ms.append(old["milliseconds"]);new_ms.append(new["milliseconds"])
    warm=dict(repetitions=10,before_median_ms=statistics.median(old_ms),after_median_ms=statistics.median(new_ms))
    deferred=route(batch44,holdout,lambda:False)
    assert deferred["deferred"]==100
    previous=[]
    for d in ("arm64","m68k"):
        p=HERE.parent/"evolution-lab"/(d+"-practice.json")
        pack=json.loads(p.read_bytes())
        assert pack["practice_only"] is True
        previous.extend(pack["rows"])
    old_practice=route(practice_batch,previous)
    new_practice=route(batch44,previous)
    assert old_practice["correct"]==new_practice["correct"]==60
    assert old_practice["errors"]==new_practice["errors"]==0
    q=holdout[0]["prompt"]
    invalid=[q+" explain",q+"\n",q.replace("MC68000","MC68020"),q.replace("Unsigned D0?","Unsigned D1?"),
             "MC68000: ADD.B D1,D0. D0=4294967296, D1=1. Carry bit C?",
             "MC68000: ADD.B D1,D0. D0=-1, D1=1. Carry bit C?",None,123]
    assert all(trace44(v) is None for v in invalid)
    source={operand_key(r) for r in original}
    assert not source & {operand_key(r) for r in holdout}
    return dict(candidate_batch_verified=True,scope="fresh synthetic deterministic route, not model eval",
                holdout_unique=len({operand_key(r) for r in holdout}),candidate_overlap=0,
                holdout_sha256=hashlib.sha256(json.dumps(holdout,sort_keys=True).encode()).hexdigest(),
                before=before,after=after,warm=warm,c_reference=len(cases),negative=len(invalid),
                paused=deferred["deferred"],old_practice=old_practice,new_practice=new_practice,
                training=False,promoted=False,practice_archived=False)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path)
    print(json.dumps(run(p.parse_args().report),sort_keys=True))
