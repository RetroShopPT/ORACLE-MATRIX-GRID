from pathlib import Path
import hashlib
import curriculum46 as c
p=Path(__file__).resolve().with_name('specialist_worker_v1.py')
raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!='6a4e11da4c87279cc6f22d0ef4884fc0a89535cb46497863fa9a19cc54b272af':
    raise ValueError('worker mismatch')
if not c.ready():
    raise ValueError('run differential first')
runs=sorted((p.parent.parent/'olie-specialist-c68k-arm64-v1/runs').glob('continuous-*'))
start=len(runs)
if start<52 or any(d.name!=f'continuous-{i+1:06d}' for i,d in enumerate(runs)):
    raise ValueError('cursor')
s=raw.decode('utf-8-sig')
for a,b in [('START45=52',f'import curriculum46\nSTART46={start}\nSTART45=52'),
('    if expand and type(i) is int and i>=START45:', '    if expand and type(i) is int and i>=START46:return curriculum46.plan(i,START46)\n    if expand and type(i) is int and i>=START45:'),
('curriculum45.batch(', 'curriculum46.batch('),
('            try:gate(root,start,True)', '            if generation==curriculum46.GEN and not curriculum46.ready():\n                return record_adaptive_skip(dest,domain,shard,generation,b"CCR evidence unavailable")\n            try:gate(root,start,True)'),
('learning_rate=0.00005 if generation>=curriculum45.OFFSET','learning_rate=curriculum46.rate(state) if generation==curriculum46.GEN else 0.00005 if generation>=curriculum45.OFFSET'),
('evaluation_scope="v45_translate"','evaluation_scope="v46_ccr" if generation==curriculum46.GEN else "v45_translate"'),
('curriculum_version="4.5"', 'curriculum_version="4.6",ccr_vectors=12800')]:
    if s.count(a)!=1:
        raise ValueError(a)
    s=s.replace(a,b)
compile(s,str(p),'exec')
with p.with_suffix('.before46').open('xb') as f:
    f.write(raw)
tmp=p.with_suffix('.tmp46')
tmp.write_bytes(s.encode())
if p.read_bytes()!=raw:
    raise ValueError('concurrent change')
tmp.replace(p)
print('first CCR cycle',start+1)
