"""Independent DIV overflow observations. Preserve raw differences, including N/Z."""
from prepare import *
w.out=base
w.guard()
rows=[]
for op in (0x80c1,0x81c1):
    for x in (0x10000,0x20000,0x7fffffff,0x40000000):
        for cc in range(32):
            rows.append((op,x,1,cc))
payload=''.join('%x %x %x %x\n'%row for row in rows).encode()
states={}
for name in ('mus','mo','original','candidate'):
    lines=sp.check_output([base/(name+'.exe')],input=payload,timeout=30).splitlines()
    if len(lines)!=len(rows): raise ValueError(name)
    states[name]=[tuple(int(x,16) for x in line.split()) for line in lines]
diffs=[]
for i,(_,a,b,s) in enumerate(rows):
    results={k:v[i] for k,v in states.items()}
    for k,row in results.items():
        if len(row)!=6 or row[:5]!=(a,b,1024,1280,4098) or row[5]&18 != ((s&16)|2):
            raise ValueError((k,i,row))
    if any(results[k][-1]&1 for k in ('original','candidate','mo')):raise ValueError(('carry change',i))
    if results['original']!=results['candidate']:raise ValueError(('regression',i))
    if len(set(results.values()))>1:
        diffs.append(dict(inputs=rows[i],flags={k:v[-1] for k,v in results.items()}))
for name,values in states.items():
    print(name,'carry set',sum(v[-1]&1 for v in values),'vs original by XNZVC',
          [sum(bool((v[-1]^o[-1])&bit) for v,o in zip(values,states['original'])) for bit in (16,8,4,2,1)])
print('overflow',len(rows),'raw CCR differences',len(diffs))
Path('overflow.tmp').write_text(json.dumps(dict(total=len(rows),differences=diffs)))
Path('overflow.tmp').replace('overflow.json')
