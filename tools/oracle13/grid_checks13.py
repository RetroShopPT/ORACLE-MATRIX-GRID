"""Only fixed OLIE data is evaluated. No source or prompts cross nodes."""
from pathlib import Path
import hashlib,json,sys,os
D=Path(__file__).resolve().parent
LAB=D.parents[1]/'olie-technical-v21' if os.name=='nt' else D/'olie43'
KINDS=('ccr','agnus')
REV='6ad12d5a235eb38aaf4a379f3b4a8ace3d416704e3c9309c28376b7f391575cd'
def checked(name,h):
    data=(LAB/name).read_bytes()
    if hashlib.sha256(data).hexdigest()!=h:raise ValueError('baseline changed')
    return data
def run(kind,part):
    if kind not in KINDS or type(part)!=int or part not in range(4):raise ValueError('unknown shard')
    if str(LAB) not in sys.path:sys.path.append(str(LAB))
    failed=count=0
    if kind=='ccr':
        checked('translate46.py','4494d8cd767752222d57c1d1f906d24b79412d47eebbd219d19791501f50fe79')
        from translate46 import TABLE
        vectors=json.loads(checked('vectors46.json',REV))
        for code,d,b,flags,out,cc in vectors[part::4]:
            op,w,_=TABLE[code]
            if op not in ('ADD','ADDX','SUB','CMP','AND','EOR','OR','MOVE'):continue
            mask=(1<<w)-1
            sign=1<<(w-1)
            a=d&mask
            b&=mask
            x=(flags>>4)&1
            signed=lambda n:n-(1<<w) if n>=sign else n
            c=v=0
            if op in ('ADD','ADDX','SUB','CMP'):
                k=1 if op.startswith('ADD') else -1
                carry=x if op=='ADDX' else 0
                t=a+k*b+carry
                c=int(not 0<=t<=mask)
                v=int(not -sign<=signed(a)+k*signed(b)+carry<sign)
                r=t&mask
                if op!='CMP':x=c
            else:r={'AND':a&b,'OR':a|b,'EOR':a^b,'MOVE':b}[op]
            z=int(r==0 and (op!='ADDX' or flags&4!=0))
            expected=(x<<4)|((r>=sign)<<3)|(z<<2)|(v<<1)|c
            count+=1
            failed+=int(cc!=expected or out!=(d if op=='CMP' else (d&~mask)|r))
    else:
        checked('translate45.py','29d5bf203de392ef634206e9e72d06ef425cf231031728f9b386652c2fc4f4c1')
        from translate45 import pixel
        for mt in range(part,256,4):
            for j in range(16):
                a,b,c=((t*(j+1))&65535 for t in (21845,13107,3855))
                expected=0
                for i in range(8):
                    if mt>>i&1:expected|=(a if i&4 else ~a)&(b if i&2 else ~b)&(c if i&1 else ~c)
                count+=1
                failed+=int(pixel(mt,a,b,c)!=(expected&65535))
    if count!=(768 if kind=='ccr' else 1024):raise ValueError('coverage')
    return dict(kind=kind,part=part,count=count,failed=failed,protocol=13)
if __name__=='__main__':
    for kind in KINDS:
        for i in range(4):print(run(kind,i))
