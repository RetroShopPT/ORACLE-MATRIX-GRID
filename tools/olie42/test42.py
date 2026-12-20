import curriculum42 as c
from collections import Counter
import tempfile
from pathlib import Path

def test():
    for x,b,n in [(65537,65535,1),(123456,123,12),(99999,0,4)]:
        bits=f'{x%65536:016b}'
        r=x
        for _ in range(n):
            r=(r//2 ^ b)%65536
        expected=[x//2**n%16,x%256*256+x//256%256,(x%65536+b+1)//65536,
                  int(bits[n:]+bits[:n],2),x+(b%16-x//2**n%16)*2**n,
                  (x+(b+128)%256-128)%16777216,4*x//2**(n%3)+4*b,
                  r,-(-x//2**n)*2**n,2**n-1-(b-x)%2**n]
        assert [int(c.problem(i,x,b,n)[1]) for i in range(10)]==expected
    assert [c.native(d,65537,255,1)[1] for d in c.ORDER[:8]]==[1,65791,2,8,65538,32769,0,1]
    with tempfile.TemporaryDirectory() as t:
        c.DIR=Path(t)
        for g in (1,2):
            rows,sha=c.generate(g)
            assert len(set(r['family'] for r in rows))==18
            assert Counter(r['split'] for r in rows)==dict(train=48000,validation=6000,test=6000)
            for k in range(600):
                p=c.plan(38+600*(g-1)+k,38)
                assert (p['generation'],p['shard'])==(g,k)
                _,batch=c.batch42(g,k,p['domain'])
                assert [len(v) for v in batch.values()]==[80,10,10]
            print(g,sha)
        print('PASS')

if __name__=='__main__':
    test()
