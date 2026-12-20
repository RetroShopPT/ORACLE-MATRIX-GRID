"""OLIE 4.1 numeric trace curriculum. No generated instructions are executed."""
from pathlib import Path
import hashlib,json,random,os
from functools import lru_cache

DOM=('c','m68k','arm64','cpp','verilog','python','swift','logic')
ORDER=DOM+DOM[:4]
DIR=Path(__file__).resolve().parent.parent/'olie-specialist-c68k-arm64-v1'/'curriculum41'

def plan(i):
    g,k=divmod(i-36,600)
    if g<0:raise ValueError('legacy')
    return dict(status='ready',domain=ORDER[k%12],generation=g+1,shard=k,name=f'continuous-{i+1:06d}')

def example(d,a,b,f):
    op=('+','^','&','|','-')[f]
    x,y=max(a,b),min(a,b)
    answer=(x+y,x^y,x&y,x|y,x-y)[f]
    check=(sum((x,y)),(x|y)-(x&y),sum(1<<j for j in range(32) if x>>j&y>>j&1),x+y-(x&y),abs(a-b))[f]
    if answer!=check or not 0<=answer<2**32:raise ValueError('range')
    if d=='m68k':
        ins=('ADD','EOR','AND','OR','SUB')[f]
        q=f'D0={x}, D1={y}. {ins}.L D1,D0. Read unsigned D0.'
    elif d=='arm64':
        ins=('ADD','EOR','AND','ORR','SUB')[f]
        q=f'W0={x}, W1={y}. {ins} W2,W0,W1. Read unsigned W2.'
    elif d=='verilog':q=f"wire [31:0] z; assign z = 32'd{x} {op} 32'd{y}; read z."
    elif d=='logic':
        desc=('add','bitwise XOR','bitwise AND','bitwise OR','subtract the second from the first')[f]
        q=f'Inputs {x} and {y}. Operation: {desc}.'
    elif d=='swift':q=f'let z = UInt32({x}) {op} UInt32({y}); read z.'
    elif d=='python':q=f'z = {x} {op} {y}; read z.'
    else:q=f'uint32_t z = {x}u {op} {y}u; read z.'
    return d.upper()+': '+q+' Return the unsigned decimal integer only.',str(answer)

@lru_cache(maxsize=1)
def generate(g):
    if not 1<=g<=100000:raise ValueError('generation limit')
    rnd=random.Random(410000+g)
    items=[]
    for k in range(600):
        d=ORDER[k%12]
        for j in range(100):
            i=k*100+j
            a=65536+(g-1)*10000+(k//12)*100+j+(5000 if k%12>=8 else 0)
            b=rnd.randrange(1,65536)
            f=(j+k+g)%5
            q,v=example(d,a,b,f)
            split='train' if j<80 else 'validation' if j<90 else 'test'
            items.append(dict(id=f'v41-{g}-{i}',domain=d,family=str(f),split=split,prompt=q,answer=v))
    if len(set(r['prompt'] for r in items))!=60000:raise ValueError('duplicates')
    raw=''.join(json.dumps(r,separators=(',',':'))+'\n' for r in items).encode()
    sha=hashlib.sha256(raw).hexdigest()
    DIR.mkdir(exist_ok=True,parents=True)
    file=DIR/f'bank-{g:06}.jsonl'
    if not file.exists():
        temp=file.with_suffix('.tmp'+str(os.getpid()))
        temp.write_bytes(raw)
        temp.replace(file)
    if hashlib.sha256(file.read_bytes()).hexdigest()!=sha:raise ValueError('bank mismatch')
    return items,sha

def batch41(g,k,d):
    items,sha=generate(g)
    rows=items[k*100:k*100+100]
    if len(rows)!=100 or any(r['domain']!=d for r in rows):raise ValueError('scope')
    return sha,{s:[r for r in rows if r['split']==s] for s in ('train','validation','test')}

if __name__=='__main__':
    from collections import Counter
    rows,sha=generate(1)
    print(sha,Counter(r['domain'] for r in rows),Counter(r['split'] for r in rows))
    for k in range(600):
        p=plan(k+36)
        assert [len(x) for x in batch41(1,k,p['domain'])[1].values()]==[80,10,10]
    assert plan(636)['generation']==2 and plan(636)['shard']==0
    print('600 batches and rollover PASS')
