from arm import *
import random, statistics, time, hashlib
w.out=base
w.guard()
if (root/'olie53/PAUSE').exists():sys.exit('paused')
seed=int(time.time()//86400)
rng=random.Random(seed)
cases=[]
for op,name in ops.items():
    for i in range(256):
        a,b=rng.getrandbits(32),rng.getrandbits(32)
        if i<32:
            a=[0,1,0x80000000,0xffffffff,0xffff,0x7fff,0x8000,0x12345678][i%8]
            b=[0,1,0xffffffff,0x80000000][i//8]
        if name.startswith('div'):
            d=rng.randint(1,32767)
            q=rng.randrange(32768)
            a=q*d+rng.randrange(d)
            if name=='divs':
                if i&1:a=(-a)&0xffffffff
                if i&2:d=-d
            b=(b&0xffff0000)|(d&65535)
        cases.append((op,a,b,i%32))
data=''.join('%x %x %x %x\n'%row for row in cases).encode()
def trace(label):
    lines=sp.check_output([base/(label+'.exe')],input=data,timeout=90).splitlines()
    if len(lines)!=len(cases):raise ValueError((label,len(lines)))
    return [tuple(int(x,16) for x in line.split()) for line in lines]
ref=trace('mus')
def compare(label,rows):
    bad=[i for i,row in enumerate(rows) if row!=ref[i]]
    print(label,len(rows),len(bad),flush=True)
    if bad:
        i=bad[0]
        raise ValueError((cases[i],ref[i],rows[i]))
for label in ['mo','original','candidate']:compare(label,trace(label))
execute=arm()
compare('ARM64',[execute(*c) for c in cases])
w.guard()
samples={'original':[],'candidate':[]}
checks=set()
for i in range(12):
    for k in list(samples)[::(-1 if i%2 else 1)]:
        check,t=sp.check_output([base/(k+'.exe'),'bench'],timeout=30).split()
        checks.add(check)
        if i:samples[k].append(float(t))
if len(checks)!=1:raise ValueError('checksum')
a,b=map(statistics.median,samples.values())
print('ns',a,b,'time change %',100*(b/a-1),'wins',sum(y<x for x,y in zip(*samples.values())),flush=True)
result=dict(time=time.time(),seed=seed,forms=ops,count=len(cases),ns=samples,median=[a,b],checksum=int(check),production=False)
Path('latest.tmp').write_text(json.dumps(result))
Path('latest.tmp').replace('latest.json')
