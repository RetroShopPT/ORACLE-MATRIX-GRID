from pathlib import Path
import shutil
base=Path(__file__).resolve().parent
p=base.parent/'olie53/worker.py'
s=p.read_text('utf8')
if not s.rstrip().endswith('        main()') or not (base/'results.json').is_file():
    raise RuntimeError('check baseline worker and validated results')
s+="""
    # Run after the original hourly cycle, including unchanged snapshots.
    extra=root/'olie54/check54.py'
    if extra.is_file() and not (extra.parent/'PAUSE').exists():
        import sys
        subprocess.run([sys.executable,'-B',extra,'--suite'],cwd=extra.parent,check=True,timeout=420)
"""
compile(s,str(p),'exec')
with p.with_suffix('.pre54').open('xb') as f:
    f.write(p.read_bytes())
p.with_suffix('.stage').write_text(s,'utf8')
p.with_suffix('.stage').replace(p)
