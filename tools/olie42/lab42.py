"""Local deterministic code search. Only pinned sources and integer templates."""
from pathlib import Path
import datetime, hashlib, json, os, random, shutil, subprocess, tempfile
import re
import curriculum42 as c

ROOT=Path(__file__).resolve().parent.parent
SRC=ROOT/'workspaces/AmigaRecompKit-Faithful-Win/native'
CC=ROOT/'toolchains/gcc-3c693050/mingw64/bin/gcc.exe'
PIN='9f48c4b776d54d21bf66ffed7a8dcbb33f653ecd1b2a832f4a2e37e39e6d4935'
OUT=c.DIR/'code-lab'
SOURCES=('neo68k_bus_prefetch.c','neo68k_bus_prefetch_test.c','neo68k_memory_bridge.c')

def snapshot(w):
    files=sorted(p for p in SRC.iterdir() if p.suffix=='.h' or p.name in SOURCES)
    data={p.name:p.read_bytes() for p in files}
    digest=hashlib.sha256(b''.join(n.encode()+hashlib.sha256(b).digest() for n,b in data.items())).hexdigest()
    if digest!=PIN:
        raise ValueError('review changed project snapshot')
    for n,b in data.items():
        (w/n).write_bytes(b)

def run(w,*args):
    env=dict(os.environ,PATH=str(CC.parent)+os.pathsep+os.environ['PATH'])
    p=subprocess.run(args,cwd=w,env=env,capture_output=True,timeout=25)
    if p.returncode:
        raise RuntimeError((p.stderr+p.stdout)[-800:].decode(errors='replace'))
    return p.stdout.decode().strip()

def build(w,name,*sources):
    exe=w/(name+'.exe')
    run(w,CC,'-std=c11','-Wall','-Wextra','-Werror','-UNDEBUG',*sources,'-o',exe)
    return run(w,exe)

def solve(w,seed):
    rng=random.Random(seed)
    vectors=[(r,x,b) for r in (1,2,4) for x,b in ((0,0),(1,0),(0,1),(4294967295,4294967295))]
    vectors.extend((rng.choice((1,2,4)),rng.getrandbits(32),rng.getrandbits(32)) for _ in range(128))
    # Read actual train rows only, never interpolate prompt text in C.
    reports=sorted((c.DIR.parent/'runs').glob('continuous-*/report.json'),reverse=True)
    g,k=1,0
    for report in reports:
        info=json.loads(report.read_bytes())
        if info.get('evaluation_scope')=='v42_project_traces':
            g,k=info['curriculum_generation'],info['continuous_shard']
            break
    bank=c.DIR/f'bank-{g:06}.jsonl'
    checked=0
    with bank.open() as file:
        for i,line in enumerate(file):
            if i>=100*k+80:
                break
            if i<100*k:
                continue
            row=json.loads(line)
            if row['split']!='train':
                raise ValueError('split')
            if row['family']=='clock':
                m=re.search(r'clock: (\d+) internal cycles at x([124]), (\d+) fixed',row['prompt'])
                x,r,b=map(int,m.groups())
                if max(x,b)>4294967295 or int(row['answer'])!=4*x//r+4*b:
                    raise ValueError('clock oracle')
                vectors.append((r,x,b))
                checked+=1
    if checked!=8:
        raise ValueError('clock count')
    cases=',\n'.join('{%du,%du,%du,%dULL}'%(r,x,b,4*x//r+4*b) for r,x,b in vectors)
    # Search a finite set of constant coefficients against independent examples.
    candidates=[(a,b) for a in (1,2,4,8) for b in (1,2,4,8)]
    rng.shuffle(candidates)
    broken=rng.choice([p for p in candidates if p!=(4,4)])
    candidates.remove(broken)
    candidates.insert(0,broken)
    def code(a,b):
        return f'((uint64_t)x * {a}u / r + (uint64_t)y * {b}u)'
    body='\n'.join(f'if ({code(a,b)} != v[i].cost) failures[{j}]++;' for j,(a,b) in enumerate(candidates))
    harness="""#include "neo68k_clock.h"
#include <stdio.h>
struct sample {unsigned r,x,y; uint64_t cost;};
static const struct sample v[]={CASES};
int main(void){
 unsigned failures[16]={0};
 uint64_t actual=0;
 if(neo68k_clock_cost(0,0,0,&actual)||neo68k_clock_cost(3,1,1,&actual)||neo68k_clock_cost(1,0,0,NULL))return 2;
 for(unsigned i=0;i<sizeof v/sizeof *v;i++){
  unsigned x=v[i].x,y=v[i].y,r=v[i].r;
  if(!neo68k_clock_cost(r,x,y,&actual)||actual!=v[i].cost)return 3;
  BODY
 }
 for(unsigned i=0;i<16;i++) printf("%u ",failures[i]);
 return 0;
}
""".replace('CASES',cases)
    (w/'search.c').write_text(harness.replace('BODY',body))
    errors=list(map(int,build(w,'search','search.c').split()))
    if len(errors)!=16 or not errors[0] or errors.count(0)!=1:
        raise ValueError('ambiguous repair')
    fixed=code(*candidates[errors.index(0)])
    final=harness.replace('BODY',f'if ({fixed} != actual) return 4;')
    extra=[(rng.choice((1,2,4)),rng.getrandbits(32),rng.getrandbits(32)) for _ in range(64)]
    holdout=',\n'.join('{%du,%du,%du,%dULL}'%(r,x,b,4*x//r+4*b) for r,x,b in extra)
    final=final.replace(cases,cases+',\n'+holdout)
    (w/'verified.c').write_text(final)
    build(w,'verified','verified.c')
    return dict(generation=g,shard=k,checked=checked,extra_tests=len(extra),cases=len(vectors),before=code(*candidates[0]),failed_before=errors[0],
                after=fixed,failed_after=0)

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    now=datetime.datetime.now(datetime.timezone.utc)
    result=dict(time=now.isoformat(),project='AmigaRecompKit',snapshot=PIN,promoted=False)
    try:
        if (c.DIR.parent/'PAUSE').exists() or shutil.disk_usage(ROOT).free<2**31:
            result.update(status='deferred')
            return
        with tempfile.TemporaryDirectory(dir=OUT) as t:
            w=Path(t)
            snapshot(w)
            result['bus']=build(w,'bus',*SOURCES)
            result['repair']=solve(w,int(now.timestamp())//3600)
            shutil.copyfile(w/'verified.c',OUT/'last-pass.c')
            result.update(status='passed')
    except Exception as e:
        result.update(status='failed',error=str(e)[:800])
        raise
    finally:
        tmp=OUT/f'{os.getpid()}.tmp'
        tmp.write_text(json.dumps(result))
        tmp.replace(OUT/'latest.json')
        with (OUT/'history.jsonl').open('a') as f:
            print(json.dumps(result),file=f)
        print(result)

if __name__=='__main__':
    main()
