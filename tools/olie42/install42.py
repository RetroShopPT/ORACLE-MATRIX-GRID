"""One-time migration on the pinned v4.1 Windows worker."""
import hashlib, os
from pathlib import Path
import curriculum42

worker=Path(__file__).resolve().with_name('specialist_worker_v1.py')
raw=worker.read_bytes()
if hashlib.sha256(raw).hexdigest()!='ffdc8311a5dc98a9de82964f09d80aa1aaae474d35349abc53505e06a3b7ecac':
    raise ValueError('worker revision mismatch')
curriculum42.generate(1)
runs=sorted((curriculum42.DIR.parent/'runs').glob('continuous-*'))
start=len(runs)
if start<36 or any(p.name!=f'continuous-{i+1:06d}' for i,p in enumerate(runs)):
    raise ValueError('run sequence')
s=raw.decode('utf-8-sig').replace('\r\n','\n')
for old,new in [
    ('import curriculum41\n',f'import curriculum41, curriculum42\nSTART42={start}\n'),
    ('    if expand and type(i) is int and i>=36:', '    if expand and type(i) is int and i>=START42:return curriculum42.plan(i,START42)\n    if expand and type(i) is int and i>=36:'),
    ('curriculum41.batch41','curriculum42.batch42'),
    ('v41_disjoint_numeric_traces','v42_project_traces'),
    ('curriculum_generations=GENERATIONS,available_exercises=3600*GENERATIONS','curriculum_version="4.2",exercises_per_generation=60000')]:
    if s.count(old)!=1:
        raise ValueError(old)
    s=s.replace(old,new)
compile(s,str(worker),'exec')
with worker.with_suffix('.py.before42').open('xb') as f:
    f.write(raw)
tmp=worker.with_suffix('.tmp42')
with tmp.open('xb') as f:
    f.write(s.encode())
if worker.read_bytes()!=raw:
    raise ValueError('concurrent change')
os.replace(tmp,worker)
print('v4.2 first planned cycle',start+1)
