from pathlib import Path
import hashlib
p=Path(__file__).with_name('oracle_auto_gateway.py')
raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!='6157a16f45885577f3a974fa3462c661c9479718198b918d44b81b8e896a365a':raise ValueError('revision')
s=raw.decode()
marker='        if self.path!="/v1/chat/completions":'
assert s.count(marker)==1 and 'if not self.allowed()' in s.split('def do_POST(self):')[1].split(marker)[0]
s=s.replace(marker,"""        if MODE=="mac" and self.path=="/v1/grid13":
            import grid_worker13
            return grid_worker13.handle(self)
"""+marker)
compile(s,str(p),'exec')
with p.with_suffix('.before13').open('xb') as f:f.write(raw)
t=p.with_suffix('.stage13')
t.write_text(s)
if p.read_bytes()!=raw:raise RuntimeError('changed')
t.replace(p)
