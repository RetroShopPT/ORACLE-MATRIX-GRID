import json, os, re, sys, tempfile, time, subprocess, hashlib
from pathlib import Path
from statistics import median
base=Path(__file__).resolve().parent
os.chdir(base)
sys.path.insert(0,str(base.parent/'olie53'))
import worker as old
old.out=base
old.guard()
src=old.src/'native/native_ea.h'
names=['mul','div','exg','cmpm']
mus=Path('mus.txt').read_text('latin1').lower().splitlines()
mo=Path('mo.txt').read_bytes()
if len(mus)!=65536 or len(mo)!=65536 or not set(mo)<=set(b'01234'):
    raise ValueError('incomplete references')
header=src.read_text('utf8')
stamp=hashlib.sha256(src.read_bytes()+Path(__file__).read_bytes()+Path('bench.c').read_bytes()+Path('mus.txt').read_bytes()+mo).hexdigest()
dest=Path('results.json')
if dest.exists() and '--force' not in sys.argv:
    last=json.loads(dest.read_text())
    if last['stamp']==stamp and 0<=time.time()-last['time']<86400:
        print('unchanged, daily check not due')
        sys.exit()
pred=[]
pairs=[]
refs=[]
errors=[]
for idx,name in enumerate(names):
    a={i for i,s in enumerate(mus) if s.startswith(name)}
    b={i for i,v in enumerate(mo) if v==49+idx}
    print(name,len(a),len(b),'disagreements',len(a^b),flush=True)
    if a!=b or not a: raise ValueError('reference mismatch')
    refs.append(a)
    label='n68_'+name+'_valid'
    original=re.search(r'static inline int '+label+r'\(uint16_t op\)\s*\{[^{}]*\}',header)[0]
    pred.append(original.replace('static inline','static __attribute__((noinline))'))
    mask=65535
    v=min(a)
    for x in a: mask &= ~(x^v)
    val=v&mask
    hits={x for x in range(65536) if x&mask==val}
    errors.append(len(hits^a))
    diff=hits-a
    # Synthesize a compact exception filter from false positives.
    for width in range(1,9):
        for shift in range(17-width):
            m=((1<<width)-1)<<shift
            if not {i&m for i in diff}&{i&m for i in a}: break
        else: continue
        break
    else: raise ValueError('no bounded repair')
    expr=f'(op & {mask}u)=={val}u'
    if width<=6:
        bits=sum(1<<j for j in {(x&m)>>shift for x in a})
        expr+=f' && ((0x{bits:x}ULL >> ((op & {m}u)>>{shift})) & 1u)'
    else:
        for x in sorted({i&m for i in diff}):expr+=f' && (op & {m}u)!={x}u'
    pred.append('static __attribute__((noinline)) int alt_'+name+'(uint16_t op){ return '+expr+'; }')
    pairs.extend([label,'alt_'+name])
with tempfile.TemporaryDirectory(dir=base) as folder:
    tmp=Path(folder)
    (tmp/'pred.h').write_text('\n'.join(pred))
    (tmp/'bench.c').write_text(Path('bench.c').read_text().replace('PAIRS',','.join(pairs)))
    subprocess.run([old.cc,'-std=c11','-O2','bench.c','-o','bench.exe'],cwd=tmp,check=True,timeout=60)
    old.guard()
    flags,*rows=subprocess.check_output([tmp/'bench.exe'],cwd=tmp,timeout=90).splitlines()
if len(flags)!=65536*8 or len(rows)!=88: raise ValueError('missing results')
report=dict(time=time.time(),stamp=stamp,production=False,functions={})
for j,name in enumerate(names):
    for col in (2*j,2*j+1):
        if {i for i,x in enumerate(flags[col::8]) if x==49}!=refs[j]:
            raise ValueError('compiled mismatch '+name)
    samples=[[float(r.split()[1]) for r in rows if int(r.split()[0])==k] for k in (2*j,2*j+1)]
    a,b=map(median,samples)
    report['functions'][name]=dict(before=errors[j],after=0,original_ns=a,candidate_ns=b,
        change_pct=round(100*(b/a-1),2),candidate=pred[2*j+1],samples=samples)
    print(name,errors[j],a,b,round(100*(b/a-1),2))
if '--suite' in sys.argv:
    import shutil
    with tempfile.TemporaryDirectory(dir=base) as folder:
        old.work=Path(folder).resolve()
        shutil.copytree(old.src/'native',old.work/'native')
        shutil.copy2(old.src/'CMakeLists.txt',old.work)
        old.suite()
        target=old.work/'native/native_ea.h'
        data=target.read_text('utf8')
        for name in ('mul','div'):
            label='n68_'+name+'_valid'
            fn=report['functions'][name]['candidate'].replace('alt_'+name,label).replace('static __attribute__((noinline))','static inline')
            data,n=re.subn(r'static inline int '+label+r'\(uint16_t op\)\s*\{[^{}]*\}',fn,data)
            if n!=1: raise ValueError('unexpected header')
        target.write_text(data,'utf8')
        old.suite()
        report['suite']='4/4 baseline and MUL+DIV'
Path('results.tmp').write_text(json.dumps(report))
Path('results.tmp').replace(dest)
