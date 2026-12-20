"""Practice only data verified by the ARM64 and Musashi differential."""
from pathlib import Path
import json,time,hashlib
import curriculum45 as old
from translate46 import TABLE,label
BASE=Path(__file__).resolve().parent
GEN=46000000
def verified():
    report=json.loads((BASE/'report46.json').read_text())
    raw=(BASE/'vectors46.json').read_bytes()
    if not (report.get('ok') and report['comparisons']==64000 and
            0<=time.time()-report['time']<10800 and hashlib.sha256(raw).hexdigest()==report['sha']):
        raise ValueError('CCR evidence unavailable')
    return report['sha'],json.loads(raw)

def ready():
    try:
        verified()
        return True
    except (OSError,ValueError,KeyError,TypeError):
        return False

def plan(i,start):
    group,pos=divmod(i-start,5)
    if pos:
        p=old.plan(start+group*4+pos-1,52)
    else:
        p=dict(status='ready',domain='m68k',generation=GEN,shard=group%128)
    p['name']=f'continuous-{i+1:06d}'
    return p

def scaffold(state):
    for p in sorted(state.glob('continuous-*/report.json'),reverse=True):
        report=json.loads(p.read_bytes())
        if report.get('evaluation_scope')=='v46_ccr':
            v=report['scores']['validation']
            return v['candidate']<=v['baseline']
    return False

def batch(g,k,d):
    if g!=GEN:
        return old.batch(g,k,d)
    if d!='m68k' or not 0<=k<128:
        raise ValueError('scope')
    sha,rows=verified()
    practice=scaffold(BASE.parent/'olie-specialist-c68k-arm64-v1/runs')
    b={'train':[],'validation':[],'test':[]}
    for j in range(100):
        idx=(j+13*k)%100
        # One vector per opcode. Fixed vector membership across repeated rotations.
        v=(k+31*idx)%128
        op,x,y,cc,out,answer=rows[idx*128+v]
        if op!=list(TABLE)[idx]:
            raise ValueError('opcode order')
        split='train' if j<80 else 'validation' if j<90 else 'test'
        prompt=f'68000 {label(op)}. D0={x}, D1={y}, initial CCR={cc}. New CCR as unsigned decimal (X=16 N=8 Z=4 V=2 C=1)?'
        family=TABLE[op][0]
        if practice and split=='train' and j%4==0:
            bit=(j//4+k)%5
            flag='CVZNX'[bit]
            prompt=f'68000 {label(op)}. D0={x}, D1={y}, initial CCR={cc}. New {flag} bit only (0 or 1)?'
            answer=answer>>bit&1
            family='bit_'+flag
        b[split].append(dict(id=f'v46-{op}-{v}',family=family,domain=d,split=split,prompt=prompt,answer=str(answer)))
    return hashlib.sha256(sha.encode()+bytes([practice])+Path(__file__).read_bytes()).hexdigest(),b

def rate(state):
    for p in sorted(state.glob('continuous-*/report.json'),reverse=True):
        report=json.loads(p.read_bytes())
        if report.get('evaluation_scope')=='v46_ccr':
            v=report['scores']['validation']
            last=report['learning_rate']
            if last not in (0.00005,0.000025):
                raise ValueError('rate')
            return 0.000025 if v['regressions'] or v['candidate']<v['baseline'] else last
    return 0.00005
