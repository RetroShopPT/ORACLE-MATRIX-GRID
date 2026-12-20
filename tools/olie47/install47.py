from pathlib import Path
import hashlib
import extra47 as c
p=Path(__file__).resolve().with_name('specialist_worker_v1.py')
raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!='46c9448124c9e1ec196d06effa47ccc42e3810de5c6a5a53ddaeea6ea2843402':
    raise ValueError('worker mismatch')
runs=sorted((p.parent.parent/'olie-specialist-c68k-arm64-v1/runs').glob('continuous-*'))
start=len(runs)
if start<103 or any(d.name!=f'continuous-{i+1:06d}' for i,d in enumerate(runs)):
    raise ValueError('cursor')
s=raw.decode('utf-8-sig')
for a,b in [('START46=103',f'import extra47\nSTART47={start}\nSTART46=103'),
('    if expand and type(i) is int and i>=START46:', '    if expand and type(i) is int and i>=START47:return extra47.plan(i,START47)\n    if expand and type(i) is int and i>=START46:'),
('curriculum46.batch(', 'extra47.batch('),
('learning_rate=curriculum46.rate(state)','learning_rate=extra47.rate(state,domain) if generation>=extra47.GEN else curriculum46.rate(state)'),
('evaluation_scope="v46_ccr"','evaluation_scope="v47_blocks" if generation>=extra47.GEN else "v46_ccr"'),
('curriculum_version="4.6"','curriculum_version="4.7",additional_examples=117200')]:
    if s.count(a)!=1:
        raise ValueError(a)
    s=s.replace(a,b)
compile(s,str(p),'exec')
with p.with_suffix('.before47').open('xb') as f:
    f.write(raw)
tmp=p.with_suffix('.tmp47')
tmp.write_bytes(s.encode())
if p.read_bytes()!=raw:
    raise ValueError('concurrent change')
tmp.replace(p)
print('first 4.7 cycle',start+1)
