"""Additional verified block, planar and timer exercises. No benchmark inputs."""
from pathlib import Path
import hashlib,random,json
import curriculum46 as old
from translate45 import OPS,result
BASE=Path(__file__).resolve().parent
LAB=BASE/'lab47'
GEN=47000000
DOM=('m68k','arm64','verilog','c')
def plan(i,start):
    group,pos=divmod(i-start,2)
    if pos:
        p=old.plan(start+group,103)
    else:
        g,k=divmod(group,1172)
        p=dict(status='ready',domain=DOM[k%4],generation=GEN+g,shard=k)
    p['name']=f'continuous-{i+1:06d}'
    return p

def question(d,i,level):
    rng=random.Random(i+470000)
    x=(i*2654435761+777)%2**32
    y=rng.getrandbits(32)
    if d in ('m68k','arm64'):
        ops=rng.sample(range(10),level+2)
        q=f'D0={x}, D1={y}. ' if d=='m68k' else f'W0={x}, W1={y}. '
        for n in ops:
            q+=list(OPS.values())[n][int(d=='arm64')]+'; '
            x=result(n,x,y)
        return q+('Unsigned D0?' if d=='m68k' else 'Unsigned W0?'),x,'block'
    if d=='verilog':
        a,b=x>>16,x&65535
        n=y%16
        left=i%2
        u=(a<<16|b) if left else (b<<16|a)
        target=((u<<n)>>16 if left else u>>n)&65535
        ref=((a<<n)|(b>>(16-n)) if left else (a>>n)|(b<<(16-n)))&65535
        if target!=ref:raise ValueError('barrel')
        return f'Agnus: new={a} old={b} desc={left} shift={n}. If desc shift new:old left then high word, else old:new right then low word. Result?',target,'barrel'
    r=1<<(y%3)
    x=x%1000000000
    return f'NEO68K: {x} internal cycles at {r}x then {y%65536} normal bus cycles. Each normal cycle costs 4 units. Total?',4*x//r+4*(y%65536),'clock'

def batch(g,k,d):
    if g<GEN:
        return old.batch(g,k,d)
    if not 0<=k<1172 or d!=DOM[k%4]:raise ValueError('scope')
    b={'train':[],'validation':[],'test':[]}
    for j in range(100):
        i=(g-GEN)*117200+k*100+j
        q,a,f=question(d,i,k//391)
        split='train' if j<80 else 'validation' if j<90 else 'test'
        b[split].append(dict(id=f'v47-{i}',family=f,domain=d,split=split,prompt=q,answer=str(a)))
    return hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name('translate45.py').read_bytes()+str(g).encode()).hexdigest(),b

def rate(state,d):
    try:
        values=json.loads((LAB/'rates.json').read_text())
        r=values[d]
        if r in (0.000025,0.00005):return r
    except (OSError,ValueError,TypeError,KeyError):pass
    return 0.000025
