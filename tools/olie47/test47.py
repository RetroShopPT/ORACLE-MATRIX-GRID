import extra47 as c
from collections import Counter
if __name__=='__main__':
    seen=set()
    for k in range(1172):
        _,b=c.batch(c.GEN,k,c.DOM[k%4])
        assert list(map(len,b.values()))==[80,10,10]
        for rows in b.values():
            for r in rows:
                assert 0<=int(r['answer'])<2**32
                seen.add(r['prompt'])
    assert len(seen)==117200
    for i in range(1500):
        p=c.plan(110+i*2+1,110)
        old=c.old.plan(110+i,103)
        assert all(p[key]==old[key] for key in ('shard','generation','domain'))
    print('PASS 117200 unique new prompts and 1500 preserved slots')
