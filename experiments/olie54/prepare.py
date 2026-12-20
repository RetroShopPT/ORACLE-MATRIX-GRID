from pathlib import Path
import os, subprocess
os.chdir(Path(__file__).resolve().parent)
root=Path.cwd().parent
cc,=(root/'toolchains').glob('llvm-mingw-*/bin/clang.exe')
os.environ['PATH']=str(cc.parent)+os.pathsep+os.environ['PATH']
m=root/'olie-technical-v21/lab46/musashi'
d=Path('vendor/Moira/Moira')
if not d.is_dir():raise ValueError('install pinned Moira first')
subprocess.run([cc,'-I',m,'mus.c',m/'m68kdasm.c','-o','mus.exe'],check=True)
subprocess.run([cc.with_name('clang++.exe'),'-std=c++20','-O0','-I',d,'mo.cpp',*sorted(d.rglob('*.cpp')),'-o','mo2.exe'],check=True)
for exe,out in [('mus.exe','mus.txt'),('mo2.exe','mo.txt')]:
    data=subprocess.check_output([Path(exe).resolve()],timeout=60)
    if (len(data.splitlines()) if out=='mus.txt' else len(data))!=65536:raise ValueError('bad trace')
    Path(out+'.tmp').write_bytes(data)
    Path(out+'.tmp').replace(out)