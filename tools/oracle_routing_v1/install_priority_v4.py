"""Install a reversible admission policy on the known combined scheduler."""
from pathlib import Path
import hashlib, os, sys, time
root = Path(__file__).resolve().parents[2]
folder = root / 'olie-technical-v21'
target = folder / 'combined_worker_v2.py'
raw = target.read_bytes()
expected = 'df7875cae9ff6c12705f0dc92f0c6a0814fb60fa27bebccadbc881cd15c265fb'
if hashlib.sha256(raw).hexdigest() != expected:
    raise SystemExit('Unexpected scheduler revision')
source = raw.decode('utf-8-sig').replace('\r\n','\n')
policy = """
def admission(name):
 from interactive_guard import interactive_busy
 if (DIR/'PAUSE').exists():return 'paused'
 if (ROOT/'xld'/'oracle_inference_active.json').exists():return 'inference'
 if name=='legacy':
  stamp=STATE/'legacy-exhausted-v4'
  if stamp.exists() and 0<=time.time()-stamp.stat().st_mtime<3600 and (DIR/'worker.py').stat().st_mtime<stamp.stat().st_mtime:
   return 'curriculum_cooldown'
 if 7<=datetime.datetime.now().hour<23:
  log=ROOT/'research-v4'/'oracle_auto_startup.log'
  if log.exists() and time.time()-log.stat().st_mtime<120:return 'recent_gateway'
  if name=='specialist':
   reports=list((STATE/'runs').glob('continuous-*/report.json'))
   if reports and time.time()-max(p.stat().st_mtime for p in reports)<60:return 'interactive_window'
  return interactive_busy(ROOT)
 return None
"""
def edit(a,b):
 global source
 if source.count(a)!=1:raise ValueError(a)
 source=source.replace(a,b)
edit('def run(window=240):',policy+'\ndef run(window=240):')
edit("   if name=='specialist' and not", """   reason=admission(name)
   if reason:
    r={'status':'resource_deferred','reason':reason}
   elif name=='specialist' and not""")
edit("   row={'worker':name", """   if name=='legacy' and r.get('status')=='new_curriculum_required':
    (STATE/'legacy-exhausted-v4').touch()
   row={'worker':name""")
edit("  time.sleep(min(10,max(0,end-time.monotonic())))","  if 7<=datetime.datetime.now().hour<23:return\n  time.sleep(min(10,max(0,end-time.monotonic())))")
compile(source,str(target),'exec')
sys.path.insert(0,str(folder))
scope={'__name__':'check'}
exec(compile(source,str(target),'exec'),scope)
print('admission',scope['admission']('specialist'),scope['admission']('legacy'))
if '--apply' in sys.argv:
 backup=folder/('combined_worker_v2.py.pre-v4-'+str(time.time_ns()))
 with backup.open('xb') as f:f.write(raw)
 tmp=target.with_suffix('.v4-tmp')
 with tmp.open('xb') as f:f.write(source.encode())
 if target.read_bytes()!=raw:raise RuntimeError('concurrent change')
 os.replace(tmp,target)
 print('installed',backup)
