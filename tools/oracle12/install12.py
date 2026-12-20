from pathlib import Path
import hashlib,sys
d=Path(__file__).resolve().parent
p=d/'bridge.py'
backup=d/'bridge.before12'
raw=p.read_bytes()
if hashlib.sha256(raw).hexdigest()!='d30e1f5ff710cb2583a252b46d45291e5154dc845e37be58476988d0a70d90fb':raise ValueError('bridge revision')
s=raw.decode('utf-8-sig')
a='    node = platform.node()'
b='    result = ask_local(http, endpoint, question, budget)'
assert s.count(a)==s.count(b)==1
s=s.replace(a,a+"""
    from .fusion12 import exact,run
    computed=exact(question)
    if computed:return computed""").replace(b,"""    if endpoint=='http://127.0.0.1:8767':
        return run(http,endpoint,question,budget,route)
"""+b)
compile(s,str(p),'exec')
if '--apply' in sys.argv:
    with backup.open('xb') as f:f.write(raw)
    tmp=d/'bridge.new12'
    tmp.write_bytes(s.encode())
    if p.read_bytes()!=raw:raise RuntimeError('concurrent change')
    tmp.replace(p)
print('OK')
