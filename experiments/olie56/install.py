from pathlib import Path
import json
base=Path(__file__).resolve().parent
p=base.parent/'olie55/cycle.py'
s=p.read_text('utf8')
r=json.loads((base/'report.json').read_text())
if r['stats']['patched']!=[0,0,0] or 'run56.py' in s or 'overflow.py' not in s:raise ValueError('check prerequisites')
s+="""
extension=root/'olie56/run56.py'
if extension.is_file() and not (extension.parent/'PAUSE').exists():
    run(sys.executable,'-B',extension)
"""
compile(s,str(p),'exec')
with p.with_suffix('.pre56').open('xb') as f:f.write(p.read_bytes())
p.with_suffix('.stage56').write_text(s,'utf8')
p.with_suffix('.stage56').replace(p)
