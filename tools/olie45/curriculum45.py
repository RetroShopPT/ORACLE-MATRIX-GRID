"""One translation batch per three existing slots. Preserve previous cursors."""
import hashlib,random
from pathlib import Path
import curriculum44 as prior
from bridge45 import local
from translate45 import CPUS,OPS,translate,result,pixel
OFFSET=1000000

def plan(i,start):
    group,pos=divmod(i-start,4)
    if pos:
        p=prior.plan(start+group*3+pos-1,49)
    else:
        g,k=divmod(group,300)
        p=dict(status='ready',domain='arm64',generation=OFFSET+g,shard=k)
    p['name']=f'continuous-{i+1:06d}'
    return p

def example(i,k,j):
    rng=random.Random(i+450000)
    n=(k+j)%10
    op=list(OPS)[n]
    cpu=CPUS[(k+j+j//10)%6]
    x,y=rng.getrandbits(32),rng.getrandbits(32)
    left=f'NEO{cpu} {OPS[op][0]} (D0=w0, D1=w1). Ignore flags.'
    asm=translate(cpu,op)
    # Choose the matching ARM instruction or compute a translated register value.
    # Seven selection and three execution cases per ten, rotating by block.
    if (j+3*(j//10)+2*k)%10>=3:
        options=[(n+v)%10 for v in (0,1,3,7)]
        rng.shuffle(options)
        menu=' '.join(f'{a+1}) {list(OPS.values())[b][1]}' for a,b in enumerate(options))
        q=f'{left} w0={x}, w1={y}. Which equivalent ARM64 instruction for all inputs? {menu} Return option number.'
        return q,options.index(n)+1,'translate'
    return f'{left} w0={x}, w1={y}. After {asm} unsigned w0?',result(n,x,y),'execute'

def batch(g,k,d):
    if g<OFFSET:
        fp,b=prior.batch(g,k,d)
        if d=='verilog' and local()['ok']:
            for j in range(16):
                m=(k*16+j)%256
                a,bv,c=0xf0f0^(139*j),0xcccc^(271*j),0xaaaa^(797*j)
                q=f'Minimig Agnus: each bit out[i]=lf[4*A[i]+2*B[i]+C[i]]. lf={m}, A={a}, B={bv}, C={c}. Unsigned out?'
                b['train'][j]=dict(id=f'v45-blit-{g}-{k}-{j}',family='blitter',domain=d,split='train',prompt=q,answer=str(pixel(m,a,bv,c)))
            fp=hashlib.sha256((fp+'blit45').encode()).hexdigest()
        return fp,b
    if d!='arm64' or not 0<=k<300:
        raise ValueError('scope')
    b={'train':[],'validation':[],'test':[]}
    for j in range(100):
        i=(g-OFFSET)*30000+k*100+j
        q,a,f=example(i,k,j)
        split='train' if j<80 else 'validation' if j<90 else 'test'
        b[split].append(dict(id=f'v45-{i}',family=f,domain=d,split=split,prompt=q,answer=str(a)))
    fp=hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name('translate45.py').read_bytes()+str(g).encode()).hexdigest()
    return fp,b
