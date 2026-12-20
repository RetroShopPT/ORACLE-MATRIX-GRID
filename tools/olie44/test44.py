import curriculum44 as c
from collections import Counter
import json
from sync44 import checked,BASE
def test():
    mem=json.loads((BASE/'memory44.json').read_text())
    checked(mem['mac'],True)
    checked(mem['windows'],False)
    for x in (0,127,128,255,65536,0xdeadbeef,0xffffffff):
        for y in (0,1,128,255,65535):
            raw=x.to_bytes(4,'big')
            a=raw[-1]
            answers=[x//256*256+y%256,(a+y%256)//256,int(a-y%256<0),int(a>=128),
                int.from_bytes(raw[-1:],'big',signed=True)%65536,x//65536,x%2,raw[0],
                ((a<<1)|(a>>7))&255,(x%65536)&y]
            assert [c.lesson(f,x,y)[1] for f in range(10)]==answers
    plans=[c.plan(i,51) for i in range(51,951)]
    assert Counter(p['domain'] for p in plans)['m68k']==400
    assert [p['shard'] for p in plans if p['generation']<=10000]==[(i+12)%600 for i in range(600)]
    prompts=set()
    for k in range(300):
        _,b=c.batch(10001,k,'m68k')
        assert list(map(len,b.values()))==[80,10,10]
        prompts.update(r['prompt'] for split in b.values() for r in split)
    assert len(prompts)==30000
    _,b=c.batch(1,6,'swift')
    assert sum(r['family']=='project' for r in b['train'])==8
    print('PASS 30000 M68K prompts, 900 slots, Swift replay, both memories')
if __name__=='__main__':
    test()
