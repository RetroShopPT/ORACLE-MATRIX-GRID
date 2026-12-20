import curriculum46 as c
from unittest.mock import patch
from collections import Counter
import tempfile,json
from pathlib import Path
def test():
    assert c.ready()
    ids=set()
    prompts=set()
    for k in range(128):
        _,b=c.batch(c.GEN,k,'m68k')
        assert [len(r) for r in b.values()]==[80,10,10]
        for rows in b.values():
            for r in rows:
                assert 0<=int(r['answer'])<32
                ids.add(r['id'])
                prompts.add(r['prompt'])
    assert len(ids)==len(prompts)==12800,(len(ids),len(prompts))
    p=[c.plan(i,103) for i in range(103,1603)]
    assert sum(r['generation']==c.GEN for r in p)==300
    for i,r in enumerate(a for a in p if a['generation']!=c.GEN):
        prior=c.old.plan(103+i,52)
        assert all(prior[k]==r[k] for k in ('generation','shard','domain'))
    with patch.object(c,'scaffold',return_value=False):
        first=c.batch(c.GEN,1,'m68k')[1]
    with patch.object(c,'scaffold',return_value=True):
        second=c.batch(c.GEN,1,'m68k')[1]
    for split in ('test','validation'):
        assert first[split]==second[split]
    assert Counter(r['family'] for r in second['train'] if r['family'].startswith('bit_'))=={'bit_'+f:4 for f in 'XNZVC'}
    with patch.object(c.time,'time',return_value=0):
        assert not c.ready()
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        assert c.rate(root)==0.00005
        q=root/'continuous-000001'
        q.mkdir()
        (q/'report.json').write_text(json.dumps(dict(evaluation_scope='v46_ccr',learning_rate=0.00005,scores=dict(validation=dict(regressions=1)))))
        assert c.rate(root)==0.000025
    print('PASS 12800 vectors, disjoint splits, 1500 slots, stale evidence, rate')
if __name__=='__main__':
    test()
