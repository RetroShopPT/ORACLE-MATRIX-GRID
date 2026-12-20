from pathlib import Path
import hashlib
import curriculum45 as c
p=Path(__file__).resolve().with_name('specialist_worker_v1.py')
raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!='71c938faca7c5380279cc60c12d08443e0568b9891c599cf431e97441e078fff':
    raise ValueError('worker mismatch')
if not c.local()['ok']:
    raise ValueError('require fresh Mac checks')
runs=sorted((c.prior.old.DIR.parent/'runs').glob('continuous-*'))
start=len(runs)
if start<49 or any(d.name!=f'continuous-{i+1:06d}' for i,d in enumerate(runs)):
    raise ValueError('cursor')
s=raw.decode('utf-8-sig')
for a,b in [('START44=49',f'import curriculum45\nSTART45={start}\nSTART44=49'),
('    if expand and type(i) is int and i>=START44:', '    if expand and type(i) is int and i>=START45:return curriculum45.plan(i,START45)\n    if expand and type(i) is int and i>=START44:'),
('curriculum44.batch(', 'curriculum45.batch('),
('learning_rate=rate44.rate(state) if generation>10000 else 1e-4','learning_rate=0.00005 if generation>=curriculum45.OFFSET else rate44.rate(state) if generation>10000 else 1e-4'),
('evaluation_scope="v44_m68k"', 'evaluation_scope="v45_translate" if generation>=curriculum45.OFFSET else "v44_m68k"'),
('curriculum_version="4.4"', 'curriculum_version="4.5",translation_extra=30000')]:
    if s.count(a)!=1:
        raise ValueError(a)
    s=s.replace(a,b)
compile(s,str(p),'exec')
with p.with_suffix('.before45').open('xb') as f:
    f.write(raw)
tmp=p.with_suffix('.tmp45')
tmp.write_bytes(s.encode())
if p.read_bytes()!=raw:
    raise ValueError('concurrent change')
tmp.replace(p)
print('First translation cycle',start+1)
