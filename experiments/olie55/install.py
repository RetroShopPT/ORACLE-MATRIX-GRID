from prepare import *
p=root/'olie53/worker.py'
s=p.read_text('utf8')
if "extra=root/'olie54/check54.py'" not in s or 'olie55' in s or not Path('validated.json').exists():
    raise ValueError('check prerequisites')
s+="""
    pilot=root/'olie55/cycle.py'
    if pilot.is_file() and not (pilot.parent/'PAUSE').exists():
        import sys
        subprocess.run([sys.executable,'-B',pilot],cwd=pilot.parent,check=True,timeout=500)
"""
compile(s,str(p),'exec')
with p.with_suffix('.pre55').open('xb') as f:f.write(p.read_bytes())
p.with_suffix('.stage55').write_text(s,'utf8')
p.with_suffix('.stage55').replace(p)
