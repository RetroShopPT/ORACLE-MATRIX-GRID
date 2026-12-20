import os,hashlib
from pathlib import Path
import curriculum44 as c
p=Path(__file__).resolve().with_name('specialist_worker_v1.py')
raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!='f54d09109a7daeec4f10d44f849892d5b6e2137ce2a31166a44fe1ac274019fb':
    raise ValueError('revision mismatch')
runs=sorted((c.old.DIR.parent/'runs').glob('continuous-*'))
start=len(runs)
if start<39 or any(p.name!=f'continuous-{i+1:06d}' for i,p in enumerate(runs)):
    raise ValueError('sequence')
s=raw.decode('utf-8-sig').replace('\r\n','\n')
for old,new in [('START42=39',f'import curriculum44\nSTART44={start}\nSTART42=39'),
 ('    if expand and type(i) is int and i>=START42:', '    if expand and type(i) is int and i>=START44:return curriculum44.plan(i,START44)\n    if expand and type(i) is int and i>=START42:'),
 ('curriculum42.batch42','curriculum44.batch'),
 ('evaluation_scope="v42_project_traces"','evaluation_scope="v44_m68k" if generation>10000 else "v44_swift" if generation and domain=="swift" else "v42_project_traces"'),
 ('curriculum_version="4.2",exercises_per_generation=60000','curriculum_version="4.4",base_exercises=60000,m68k_extra=30000')]:
    if s.count(old)!=1:
        raise ValueError(old)
    s=s.replace(old,new)
compile(s,str(p),'exec')
with p.with_suffix('.before44').open('xb') as f:
    f.write(raw)
tmp=p.with_suffix('.tmp44')
tmp.write_text(s,encoding='utf-8')
if p.read_bytes()!=raw:
    raise ValueError('concurrent change')
tmp.replace(p)
print('start',start+1)
