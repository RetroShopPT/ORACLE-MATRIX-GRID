"""Deterministic OLIE v4.2 numeric reasoning for the specialist worker."""
from pathlib import Path
import hashlib, json, os, random
from functools import lru_cache

ORDER = ('c','m68k','arm64','cpp','verilog','python','swift','logic','c','m68k','arm64','cpp')
DIR = Path(__file__).resolve().parent.parent/'olie-specialist-c68k-arm64-v1'/'curriculum42'
FAMILIES = ('field','endian','carry','rotate','merge','branch','clock','pipeline','repair','ring')

def plan(i, start):
    g,k = divmod(i-start,600)
    if g < 0:
        raise ValueError('legacy')
    return dict(status='ready', domain=ORDER[k%12], generation=g+1,
                shard=k, name=f'continuous-{i+1:06d}')

def problem(f,x,b,n):
    m = 65535
    lo = x & m
    cases = [
        (f'Extract bits {n+3}..{n} inclusive of {x} (LSB=0).', (x>>n)&15),
        (f'Store {x} as big endian uint32. Read bytes 2,3 as little endian uint16 (zero based).', int.from_bytes(x.to_bytes(4,'big')[2:],'little')),
        (f'Add low 16 bits of {x} and {b} with carry-in 1. Return carry-out.', int(lo+b+1>m)),
        (f'Rotate low 16 bits of {x} left {n} within 16 bits.', ((lo<<n)|(lo>>(16-n)))&m),
        (f'Replace bits {n+3}..{n} of {x} with low nibble of {b} (LSB=0).', (x&~(15<<n))|((b&15)<<n)),
        (f'PC after fetch={x}. Add signed 8-bit displacement encoded by low byte of {b}. Wrap to 24 bits.', (x+int.from_bytes(bytes([b%256]),'big',signed=True))%2**24),
        (f'NEO68K clock: {x} internal cycles at x{1<<(n%3)}, {b} fixed bus ticks. Each base cycle or tick costs 4 units. Scale internal only. Total units?', x*(4>>(n%3))+4*b),
        (f'For r={x}, repeat {n} times: r=((r>>1) XOR {b}) AND 65535. Final r?', None),
        (f'Fix uint32 alignment bug: ({x}+{(1<<n)-1}) & {(1<<n)-1} should round {x} UP to multiple of {1<<n}. Return corrected result.', ((x+(1<<n)-1)>>n)<<n),
        (f'Ring capacity {1<<n}, one empty slot. Read index={x} modulo capacity, write index={b} modulo capacity. Free slots?', (x-b-1)%(1<<n))]
    q,v = cases[f]
    if v is None:
        v=x
        for _ in range(n):
            v=((v>>1)^b)&m
    if not 0<=v<2**32:
        raise ValueError('range')
    return q,str(v)

def native(d,x,b,n):
    return {
        'm68k':(f'D0={x}, D1={b}. MOVE.B D1,D0. Unsigned D0?', x//256*256+b%256),
        'arm64':(f'W0={x}. UBFIZ W1,W0,#{n},#8. Unsigned W1?', (x%256)<<n),
        'c':(f'uint32_t x={x}u; x ^= x >> {n}; return x & 255u;', (x^(x>>n))%256),
        'cpp':(f'std::popcount(uint32_t({x}) ^ {b}u) ?', bin(x^b).count('1')),
        'verilog':(f"reg [31:0] a={x}, b={b}; at one edge a <= b; b <= a + 1; read b after NBA.",x+1),
        'python':(f'sum(divmod({x}, {n+1})) ?',sum(divmod(x,n+1))),
        'swift':(f'UInt8(truncatingIfNeeded: {x}) &+ UInt8({b%256}) ?', (x+b)%256),
        'logic':(f'Gray encode {x} then extract low {n} bits.', (x^(x>>1))%(1<<n))
    }[d]

@lru_cache(maxsize=1)
def generate(g):
    if not 1<=g<=10000:
        raise ValueError('generation')
    rng=random.Random(420000+g)
    items=[]
    for k in range(600):
        d=ORDER[k%12]
        for j in range(100):
            i=k*100+j
            x=65536+(g-1)*60000+(i*7919)%60000
            f=(j+k+g)%10
            q,v=problem(f,x,rng.randrange(65536),rng.randint(1,4+4*(k//200)))
            if f==0 and (k//12)%2:
                q,v=native(d,x,rng.randrange(65536),rng.randint(1,12))
                v=str(v)
                f=-1
            split='train' if j<80 else 'validation' if j<90 else 'test'
            items.append(dict(id=f'v42-{g}-{i}',domain=d,family=FAMILIES[f] if f>=0 else d+'_native',
                              level=k//200+1,split=split,prompt=d.upper()+': '+q,answer=v))
    if len({r['prompt'] for r in items})!=60000:
        raise ValueError('duplicates')
    raw=''.join(json.dumps(r,separators=(',',':'))+'\n' for r in items).encode()
    sha=hashlib.sha256(raw).hexdigest()
    DIR.mkdir(exist_ok=True,parents=True)
    file=DIR/f'bank-{g:06}.jsonl'
    if not file.exists():
        temp=file.with_suffix('.tmp'+str(os.getpid()))
        temp.write_bytes(raw)
        temp.replace(file)
    if hashlib.sha256(file.read_bytes()).hexdigest()!=sha:
        raise ValueError('bank mismatch')
    return items,sha

def batch42(g,k,d):
    items,sha=generate(g)
    rows=items[k*100:k*100+100]
    if len(rows)!=100 or any(r['domain']!=d for r in rows):
        raise ValueError('scope')
    return sha,{s:[r for r in rows if r['split']==s] for s in ('train','validation','test')}
