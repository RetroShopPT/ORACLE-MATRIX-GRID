import curriculum45 as c
from collections import Counter
from unittest.mock import patch
def test():
    plans=[c.plan(i,55) for i in range(55,1255)]
    assert Counter(p['domain'] for p in plans)['m68k']==400
    assert Counter(p['domain'] for p in plans)['arm64']==400
    assert sum(p['generation']>=c.OFFSET for p in plans)==300
    for i,p in enumerate(p for p in plans if p['generation']<c.OFFSET):
        ref=c.prior.plan(55+i,49)
        assert all(p[key]==ref[key] for key in ('generation','domain','shard'))
    seen=set()
    for k in range(300):
        _,b=c.batch(c.OFFSET,k,'arm64')
        assert [len(v) for v in b.values()]==[80,10,10]
        for split,rows in b.items():
            factor=8 if split=='train' else 1
            assert Counter(r['family'] for r in rows)=={'translate':7*factor,'execute':3*factor}
            assert len({r['prompt'].split()[0] for r in rows})==6
            for r in rows:
                assert r['prompt'] not in seen
                seen.add(r['prompt'])
                if r['family']=='translate':
                    name=r['prompt'].split(' ',1)[1].split(' (')[0]
                    target=dict(c.OPS.values())[name]
                    assert r['answer']+') '+target in r['prompt']
    assert len(seen)==30000
    with patch.object(c,'local',return_value={'ok':True}):
        _,b=c.batch(1,4,'verilog')
        assert sum(r['family']=='blitter' for r in b['train'])==16
    for cpu in c.CPUS:
        for opcode in c.OPS:
            assert c.translate(cpu,opcode)==c.OPS[opcode][1]
    try:
        c.translate(68000,0xffff)
    except ValueError:
        pass
    else:
        raise AssertionError('unsupported opcode accepted')
    print('PASS 1200 slots, 30000 translation examples, blitter training and unsupported opcode')
if __name__=='__main__':
    test()
