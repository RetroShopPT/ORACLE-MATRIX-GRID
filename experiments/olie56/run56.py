from pathlib import Path
import os,sys,subprocess as sp,hashlib,time,random,json,re
here=Path(__file__).resolve().parent
prev=here.parent/'olie55'
sys.path.insert(0,str(prev))
import arm
os.chdir(here)
arm.w.out=here
arm.base=here
arm.w.guard()
if any((here.parent/d/'PAUSE').exists() for d in ('olie53','olie54','olie55')):sys.exit('paused')
cc=arm.cc
m=prev/'musashi'
def build():
    source=(m/'m68kops.c').read_text('latin1')
    def repair(match):
        text=match[0]
        if text.count('FLAG_V = VFLAG_SET;')!=1: raise ValueError('review upstream')
        text=text.replace('FLAG_V = VFLAG_SET;', 'FLAG_C = CFLAG_CLEAR; FLAG_V = VFLAG_SET;')
        if 'divs_' in text:
            text,n=re.subn(r'if\(\(uint32\)\*r_dst == 0x80000000 && src == -1\)\s*\{[^}]*\}',
                'if((uint32)*r_dst == 0x80000000 && src == -1){FLAG_C=CFLAG_CLEAR;FLAG_V=VFLAG_SET;return;}',text)
            if n!=1:raise ValueError('signed guard changed')
        return text
    source,n=re.subn(r'static void m68k_op_div[su]_16_d\(void\)\s*\{.*?\n\}',repair,source,flags=re.S)
    if n!=2:raise ValueError('unexpected handlers')
    Path('patched.c').write_text(source,'latin1')
    def compile(*args):sp.run([cc,*args],check=True,timeout=140)
    compile('-I',m,'-I',prev,prev/'mus.c',m/'m68kcpu.c','patched.c',m/'softfloat/softfloat.c','-o','fixed.exe')
    for k in ('original','candidate'):
        compile('-O2','-I',prev/k/'native','hunk.c',prev/k/'build/libneo_research.a','-o',k+'-hunk.exe')
def translate(op,desc):
    name,bits=desc
    code='unsigned a=p[0],b=p[1],s=p[5],r;'
    if name.startswith('div'):
        t='int' if name=='divs' else 'unsigned'
        code+=f'{t} u=a,v=({t} short)b;'.replace('int short','short')
        code+='if(!v)return;long long q=(long long)u/v;'
        cond='q < -32768 || q>32767' if name=='divs' else 'q>65535'
        code+='if('+cond+'){p[5]=(s&28)|2;p[4]+=2;return;}'
        code+='r=q&65535;a=((unsigned)(u-q*v)<<16)|r;s=(s&16)|((r>>15)*8)|(!r*4);'
    else:
        sym=dict(add='+',sub='-',cmp='-',eor='^',and_='&',or_='|')[name]
        code+=f'unsigned m={2**bits-1}u,h={2**(bits-1)}u,x=a&m,y=b&m;r=(x{sym}y)&m;'
        if name!='cmp':code+='a=(a&~m)|r;'
        code+='s=(s&16)|(!r*4)|((r&h)?8:0);'
        if name in ('add','sub','cmp'):
            code+='unsigned c=' + ('r<x;' if name=='add' else 'x<y;')
            code+='s|=c|((' + ('~' if name=='add' else '')+'(x^y)&(x^r)&h)?2:0);'
            if name!='cmp':code+='s=(s&15)|(c<<4);'
    return f'void op{op}(unsigned*p){{'+code+'p[0]=a;p[4]+=2;p[5]=s;}\n'
def check():
    arm.ops={base+64*i:(name,width) for base,name in [(0xd001,'add'),(0x9001,'sub'),(0xb001,'cmp'),(0xc001,'and_'),(0x8001,'or_'),(0xb300,'eor')] for i,width in enumerate((8,16,32))}
    arm.ops.update({0x80c1:('divu',16),0x81c1:('divs',16)})
    arm.translate=translate
    arm.run=lambda *args:sp.run(args,check=True,timeout=60)
    execute=arm.arm()
    seed=int(time.time()//86400)
    rng=random.Random(seed)
    edges=[0,1,127,128,255,256,32767,32768,65535,65536,0x7fffffff,0x80000000,0xffffffff]
    normal=[]
    overflow=[]
    for op,(name,width) in arm.ops.items():
        for i in range(512):
            a,b=(edges[i//13],edges[i%13]) if i<169 else (rng.getrandbits(32),rng.getrandbits(32))
            if name.startswith('div'):
                a,b=(a&32767),((b%32767)+1)
            normal.append((op,a,b,i%32))
    for op in (0x80c1,0x81c1):
        for a in (65536,131072,0x7fffffff,0x40000000):
            for s in range(32):overflow.append((op,a,1,s))
    overflow.extend((0x81c1,0x80000000,65535,s) for s in range(32))
    cases=normal+overflow
    data=''.join('%x %x %x %x\n'%row for row in cases).encode()
    def trace(path):
        rows=sp.check_output([path],input=data,timeout=60).splitlines()
        if len(rows)!=len(cases):raise ValueError('short trace')
        return [tuple(int(x,16) for x in line.split()) for line in rows]
    engines={k:trace(prev/(k+'.exe')) for k in ('mus','mo','original','candidate')}
    engines['patched']=trace(here/'fixed.exe')
    engines['arm']=[execute(*row) for row in cases]
    stats={}
    for k,rows in engines.items():
        raw=defined=ordinary=0
        for i,(row,ref) in enumerate(zip(rows,engines['original'])):
            if i<len(normal):
                ordinary+=row!=ref
            else:
                _,a,b,s=cases[i]
                raw+=row!=ref
                defined+=row[:5]!=(a,b,1024,1280,4098) or row[5]&19!=((s&16)|2)
        print(k,ordinary,raw,defined,flush=True)
        stats[k]=[ordinary,raw,defined]
        if ordinary or (defined and k!='mus'):raise ValueError(k)
    return dict(seed=seed,normal=len(normal),overflow=len(overflow),stats=stats,production=False)
if __name__=='__main__':
    files=[Path('hunk.c'),Path(__file__),m/'m68kops.c',m/'m68kcpu.c',prev/'mus.c',prev/'common.h']
    for k in ('candidate','original'):files.extend([prev/k/'build/libneo_research.a',prev/k/'native/neo68k_bus_cpu_test.c'])
    key=hashlib.sha256(b''.join(hashlib.sha256(f.read_bytes()).digest() for f in files)).hexdigest()
    report=Path('report.json')
    if not report.exists() or json.loads(report.read_text())['key']!=key or not all(Path(f).exists() for f in ('fixed.exe','original-hunk.exe','candidate-hunk.exe')):build()
    result=check()
    result['amiga']=sp.check_output([sys.executable,'-B','amiga.py'],text=True,timeout=50)
    result.update(key=key,time=time.time())
    Path('report.tmp').write_text(json.dumps(result))
    Path('report.tmp').replace(report)
