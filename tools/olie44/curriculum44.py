"""Interleave one dedicated 68000 batch with two existing specialist batches."""
from pathlib import Path
import hashlib,json,random
import curriculum42 as old
from sync44 import checked
from projects44 import BASE,project_prompt

def plan(i,start):
    group,pos=divmod(i-start,3)
    if pos:
        p=old.plan(start+2*group+pos-1,39)
    else:
        g,k=divmod(group,300)
        p=dict(status='ready',domain='m68k',generation=10001+g,shard=k)
    p['name']=f'continuous-{i+1:06d}'
    return p

def lesson(f,x,y):
    low=x&255
    word=x&65535
    base=x-low
    b=y&255
    return [
        (f'MOVE.B D1,D0. D0={x}, D1={y}. Unsigned D0?',base+b),
        (f'ADD.B D1,D0. D0={x}, D1={y}. Carry bit C?',int(low+b>=256)),
        (f'SUB.B D1,D0. D0={x}, D1={y}. Borrow bit C?',int(low<b)),
        (f'TST.B D0 with D0={x}. Negative bit N?',low>>7),
        (f'EXT.W D0 with D0={x}. Low word unsigned?',low+(65280 if low>=128 else 0)),
        (f'SWAP D0 with D0={x}. New low word?',x>>16),
        (f'LSR.W #1,D0 with D0={x}. New carry bit?',x&1),
        (f'MOVE.L D0,(A0) with D0={x}. First byte at aligned A0?',x>>24),
        (f'ROL.B #1,D0 with D0={x}. Low byte unsigned?',(low*2%256)+(low>>7)),
        (f'AND.W D1,D0 with D0={x}, D1={y}. Low word unsigned?',word&y)
    ][f]

def batch(g,k,d):
    if g<=10000:
        fingerprint,b=old.batch42(g,k,d)
        if d=='swift':
            mem=checked(json.loads((BASE/'memory44.json').read_text())['mac'],True)
            sel=[(k//12*8+j)%48 for j in range(8)]
            b['train'][:8]=[dict(id=f'v44-swift-{i}',family='project',domain=d,split='train',
                prompt=project_prompt(i),answer=str(mem['swift'][i])) for i in sel]
            fingerprint=hashlib.sha256((fingerprint+json.dumps(mem,sort_keys=True)).encode()).hexdigest()
        return fingerprint,b
    if d!='m68k' or not 0<=k<300:
        raise ValueError('scope')
    b={'train':[],'validation':[],'test':[]}
    rng=random.Random(440000+g*300+k)
    for j in range(100):
        i=(g-10001)*30000+k*100+j
        x=(i*2654435761+7357)%2**32
        f=(j+k)%10
        q,a=lesson(f,x,rng.randrange(65536))
        split='train' if j<80 else 'validation' if j<90 else 'test'
        b[split].append(dict(id=f'v44-m68k-{i}',family=str(f),domain=d,split=split,
                             prompt='MC68000: '+q,answer=str(a)))
    return hashlib.sha256(Path(__file__).read_bytes()+str(g).encode()).hexdigest(),b
