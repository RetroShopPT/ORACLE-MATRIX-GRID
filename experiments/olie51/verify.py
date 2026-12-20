import sys
from pathlib import Path
sys.path.insert(0,'continuous-specialist')
sys.path.insert(0,'oracle-fusion')
import xld_continuous as x
from oracle_routing_v1 import olie51 as o
import tempfile
with tempfile.TemporaryDirectory() as t:
    o.BASE=Path(t)
    def bad():return dict(complete=True,answer='42677')
    def fail():raise AssertionError()
    assert o.route('Quanto e 173 * 249? Responde apenas com o numero.',bad)['answer']=='43077'
    assert o.route('811 * 17',fail)['answer']=='13787'
    assert o.route('123 * 17 euros',bad)==bad()
    assert o.route('3 + 4',lambda:dict(complete=False))==dict(complete=False)
    assert not o.marker('add').exists()
    for op in ('add','sub','mul'):
        for a in range(100):
            for b in range(100):
                assert int(o.solve(op,a,b))=={'add':a+b,'sub':a-b,'mul':a*b}[op]
for i,task in enumerate(x.EXPANDED_TASKS):
    w,r=x.train(task,25+i,[0,0,0],True)
    assert r['accepted_experimental'] and not r['production_promoted']
    _,r=x.train(task,29+i,w,True)
    assert r['audit_only'] and not r['accepted_experimental']
    print(task,r['validation_after'],r['audit_after'],r['edges_after'])

