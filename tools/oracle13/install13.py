from pathlib import Path
import hashlib
root=Path(__file__).resolve().parents[2]
p=root/'oracle-fusion/oracle_routing_v1/bridge.py'
m=root/'oracle-fusion/oracle_mcp_v1.py'
def prepare(path,h,a,b):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=h:raise ValueError(path.name)
    s=raw.decode('utf-8-sig')
    if s.count(a)!=1:raise ValueError('baseline')
    s=s.replace(a,b)
    compile(s,str(path),'exec')
    t=path.with_suffix('.stage13')
    t.write_bytes(s.encode())
    return t,raw
old=next(x for x in m.read_text().splitlines() if x.startswith("        p=ROOT/'auto-dispatch'; return "))
new="""        import sys as _sys
        _sys.path.insert(0,str(ROOT/'deploy/matrix-grid-m2'))
        import grid13
        return dict(node=platform.node(),version='1.3.0',recent=grid13.status())
"""
a,ar=prepare(p,'00e6822f466613245744df5abe070e0a81c3df267401b9af563db2afefba7887','from .fusion12 import exact,run','from .fusion13 import exact,run')
b,br=prepare(m,'066ef3970779fa55eae8e6eb6403fa904e87a50c8fd3e898deab254ea0de4d57',old,new)
for path,data in [(p,ar),(m,br)]:
    if path.read_bytes()!=data:raise RuntimeError('changed')
    with path.with_suffix('.before13').open('xb') as f:f.write(data)
a.replace(p)
b.replace(m)
print('1.3 installed')
