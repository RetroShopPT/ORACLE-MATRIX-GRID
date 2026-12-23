"""Local validation-driven practice queue. No model or network calls."""
import json, os, random, sys, time
from pathlib import Path
from collections import defaultdict
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
TECH=ROOT/'olie-technical-v21'
STATE=ROOT/'olie-specialist-c68k-arm64-v1'
sys.path.insert(0,str(TECH))

def summary(paths):
    groups=defaultdict(list)
    for path in paths:
        r=json.loads(path.read_bytes())
        v=r['scores']['validation']
        key=(r['domain'],r['evaluation_scope'])
        if len(groups[key])<3:
            groups[key].append((v['candidate']-v['baseline'],v['regressions']))
    return sorted([d,s] for (d,s),scores in groups.items()
        if d in ('arm64','m68k') and len(scores)==3 and all(g<=0 or reg for g,reg in scores))

def practice(domain,seed):
    import translate45 as ref
    rng=random.Random(seed)
    exercises=[]
    for op,(mc,arm) in enumerate(ref.OPS.values()):
        for bits in (8,16,32):
            x,y=rng.getrandbits(bits),rng.getrandbits(bits)
            if domain=='arm64':
                prompt=f'W0={x}, W1={y}. {arm}. Unsigned W0?'
            else:
                prompt=f'D0={x}, D1={y}. {mc}. Unsigned D0?'
            lo=x%65536
            want=[x+y,x-y,x&y,x|y,x^y,lo*65536+x//65536,
                  (x&0xffffff00)|(y&255),(x&0xffff0000)|(y&65535),
                  lo-65536 if lo>=32768 else lo,4294967295-x][op]%(2**32)
            if ref.result(op,x,y)!=want:raise ValueError('reference mismatch')
            exercises.append(dict(prompt=prompt,answer=str(want),operand_bits=bits))
    return exercises

def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=True),encoding='utf8')
    os.replace(tmp,path)

def check_packs():
    from trace_tool import trace
    from remediation import parse_pack,verify
    result={}
    for domain in ('arm64','m68k'):
        path=HERE/(domain+'-practice.json')
        if not path.exists():continue
        try:
            # Checking and repair share the same deterministic provenance gate.
            pack=parse_pack(path.read_bytes())
            expected=verify(pack,domain,practice,trace)
        except (ValueError,TypeError,KeyError,AttributeError,OSError):
            result[domain]={'status':'review','reason':'provenance_or_reference_mismatch'}
            continue
        hits=sum(type(row['answer']) is str and row['answer']==want['answer']
                 for row,want in zip(pack['rows'],expected))
        result[domain]=dict(correct=hits,total=30,status='checked' if hits==30 else 'review')
    return result

def main():
    if any((p/'PAUSE').exists() for p in (ROOT,HERE,TECH,STATE)) or (ROOT/'xld/oracle_inference_active.json').exists():return
    from guard import lock
    sys.path.insert(0,str(ROOT/'olie53'))
    import worker
    worker.guard()
    from contextlib import ExitStack
    with ExitStack() as stack:
        try:
            stack.enter_context(lock(ROOT/'xld/worker.lock'))
        except PermissionError:
            save(HERE/'deferred.json',dict(at=int(time.time()),reason='lock_unavailable'))
            return
        slot=int(time.time()//300)
        out=HERE/f'audit-{slot}.json'
        if out.exists():return
        paths=sorted((STATE/'runs').glob('continuous-*/report.json'),reverse=True)[:80]
        weak=summary(paths)
        report=dict(slot=slot,reports=len(paths),weak=weak,training=False,promoted=False)
        for domain,scope in weak:
            path=HERE/(domain+'-practice.json')
            if path.exists():continue
            rows=practice(domain,slot)
            save(path,dict(domain=domain,source_scope=scope,seed=slot,practice_only=True,rows=rows))
            report['prepared']=[domain,len(rows)]
            break
        report['tool_only']=check_packs()
        if 'prepared' not in report:
            from remediation import attempt
            from trace_tool import trace
            def allowed():
                return not (any((p/'PAUSE').exists() for p in (ROOT,HERE,TECH,STATE,ROOT/'olie53')) or (ROOT/'xld/oracle_inference_active.json').exists())
            report['remediation']=attempt(HERE,report['tool_only'],weak,practice,trace,allowed)
            if report['remediation']['status']=='repaired':report['tool_only_after']=check_packs()
        save(out,report)
        for f in HERE.glob('audit-*.json'):
            if f.stem[6:].isdigit() and int(f.stem[6:])<slot-2016:f.unlink()
        print(json.dumps(report))

if __name__=='__main__':
    main()
