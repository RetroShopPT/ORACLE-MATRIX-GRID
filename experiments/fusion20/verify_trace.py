import json,subprocess,sys,random,tempfile
from pathlib import Path
from trace_tool import OPS,trace,practice_batch,batch
here=Path(__file__).resolve().parent
root=here.parents[1]
sys.path.insert(0,str(root/'olie53'))
import worker
worker.guard()
assert __debug__
before=after=0
for d in ('arm64','m68k'):
    rows=json.loads((here.parent/'evolution-lab'/(d+'-practice.json')).read_bytes())['rows']
    q=[x['prompt'] for x in rows]
    assert len(set(q))==len(q)==30
    for func in (batch,practice_batch):
        got=func(q,allowed=lambda:True)
        assert not any(x['status']=='error' for x in got)
        hits=sum(x.get('answer')==y['answer'] for x,y in zip(got,rows))
        if func==batch:before+=hits
        else:after+=hits
    assert all(x['status']=='deferred' for x in practice_batch(q,lambda:False))
print('exact coverage',before,after)
assert after==60
rng=random.Random(274)
pairs=[(a,b) for a in (0,127,255,32767,32768,65535,2147483648,4294967295) for b in (0,1,65535,4294967295)]
pairs.extend((rng.getrandbits(32),rng.getrandbits(32)) for _ in range(128))
cases=[(i,x,y) for i in range(10) for x,y in pairs]
with tempfile.TemporaryDirectory(dir=here) as tmp:
    exe=Path(tmp)/'reference.exe'
    subprocess.run([worker.cc,'-std=c11','-Wall','-Werror',here/'reference.c','-o',exe],check=True,timeout=30)
    expected=subprocess.check_output([exe],input=''.join('%d %d %d\n'%z for z in cases).encode(),timeout=8).decode().splitlines()
assert len(expected)==len(cases)
for reg in OPS:
    for (i,x,y),want in zip(cases,expected):
        query=f'{reg}0={x}, {reg}1={y}. {OPS[reg][i]}. Unsigned {reg}0?'
        assert trace(query)['answer']==want
for q in ('D0=1, W1=2. ADD.L D1,D0. Unsigned D0?', 'D0=1, D1=2. ADD.L D1,D0. Unsigned W0?',
          'W0=4294967296, W1=1. mvn w0,w0. Unsigned W0?',query+' explain',query+'\n', 'D0=1, D1=2. mvn w0,w0. Unsigned D0?'):
    assert trace(q) is None
print('C comparison',len(cases)*2,'negative 6, pause 60')
