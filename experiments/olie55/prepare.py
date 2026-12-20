from pathlib import Path
import subprocess as sp,os,shutil,sys,json,re
base=Path(__file__).resolve().parent
os.chdir(base)
root=base.parent
sys.path.insert(0,str(root/'olie53'))
import worker as w
cc=w.cc
def run(*a,cwd=base):
 sp.run(a,cwd=cwd,check=True,timeout=420)
def build():
 w.guard()
 m=base/'musashi'
 shutil.copytree(root/'olie-technical-v21/lab46/musashi',m,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.git'))
 run(cc,'m68kmake.c','-o','gen.exe',cwd=m)
 run(m/'gen.exe',cwd=m)
 run(cc,'-I',m,'mus.c',m/'m68kcpu.c',m/'m68kops.c',m/'softfloat/softfloat.c','-o','mus.exe')
 for label in ('original','candidate'):
    w.guard()
    d=base/label
    if d.exists() and not (d/'.olie55').is_file(): raise ValueError('unmanaged directory')
    if d.exists():shutil.rmtree(d)
    shutil.copytree(w.src/'native',d/'native')
    (d/'.olie55').touch()
    shutil.copy2(w.src/'CMakeLists.txt',d)
    if label=='candidate':
        p=d/'native/native_ea.h'
        s=p.read_text('utf8')
        for k in ('mul','div'):
            name='n68_'+k+'_valid'
            fn=json.loads((root/'olie54/results.json').read_text())['functions'][k]['candidate']
            if not re.fullmatch(r'static __attribute__\(\(noinline\)\) int alt_'+k+r'\(uint16_t op\)\s*\{ return [0-9uULxabcdefop() &>=]+; \}',fn):raise ValueError(fn)
            fn=fn.replace('alt_'+k,name).replace('static __attribute__((noinline))','static inline')
            s,n=re.subn(r'static inline int '+name+r'\(uint16_t op\)\s*\{[^{}]*\}',fn,s)
            if n!=1: raise ValueError(name)
        p.write_text(s,'utf8')
    run(w.tools/'cmake.exe','-S',d,'-B',d/'build','-G','Ninja','-DCMAKE_C_FLAGS=-O2','-DCMAKE_MAKE_PROGRAM='+w.ninja.as_posix(),'-DCMAKE_C_COMPILER='+cc.as_posix())
    run(w.tools/'cmake.exe','--build',d/'build','--target','neo_research','-j','2')
    run(cc,'-O2','-I',d/'native','neo.c',d/'build/libneo_research.a','-o',label+'.exe')
if __name__=='__main__':build()
