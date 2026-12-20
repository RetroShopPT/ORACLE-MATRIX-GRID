from prepare import *
import time,hashlib
w.out=base
w.guard()
if any((root/x/'PAUSE').exists() for x in ('olie53','olie54')):sys.exit('paused')
def fingerprint():
    h=hashlib.sha256()
    for f in [w.src/'CMakeLists.txt',*sorted((w.src/'native').rglob('*')),base/'neo.c',base/'common.h',base/'mus.c',base/'prepare.py']:
        if f.is_file():
            h.update(f.name.encode())
            h.update(hashlib.sha256(f.read_bytes()).digest())
    funcs=json.loads((root/'olie54/results.json').read_text())['functions']
    for k in ('mul','div'):h.update(funcs[k]['candidate'].encode())
    return h.hexdigest()
stamp=Path('validated.json')
key=fingerprint()
prev=json.loads(stamp.read_text()) if stamp.exists() else {}
if prev.get('key')!=key or any(not Path(k+'.exe').exists() for k in ('original','candidate','mus')):
    build()
    if fingerprint()!=key:raise ValueError('input changed')
run(sys.executable,'-B','check55.py')
run(sys.executable,'-B','overflow.py')
if prev.get('key')!=key or not Path('suite.json').is_file() or time.time()-Path('suite.json').stat().st_mtime>86400:
    run(sys.executable,'-B','suite.py')
if fingerprint()!=key:raise ValueError('inputs changed during checks')
Path('validated.tmp').write_text(json.dumps(dict(key=key,time=time.time())))
Path('validated.tmp').replace(stamp)
