"""Local synthetic comparison; existing OLIE 5.5 executables plus known source references."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time
import statistics
import json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'olie53'))
import worker
worker.guard()
import olie_div as candidate


def load_old():
    spec = importlib.util.spec_from_file_location('reference_before', HERE/'before.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compile_probes():
    # Build small standalone probes from the existing trusted local references.
    # No project source modifications.
    src=ROOT/'olie55'
    common=(src/'common.h').read_text('utf8')
    marker='store(4,0x1000);'
    if common.count(marker)!=1:
        raise ValueError('harness changed')
    (HERE/'common.h').write_text(common.replace(marker,marker+'store(20,0x1400);store(0x1400,0x4e714e71);'),'utf8')
    for f in ('mo.cpp','mus.c'):
        (HERE/f).write_bytes((src/f).read_bytes())
    mus=src/'musashi'
    mo=ROOT/'olie54/vendor/Moira/Moira'
    commands=[
      [worker.cc,'-I',mus,'mus.c',mus/'m68kcpu.c',mus/'m68kops.c',mus/'softfloat/softfloat.c','-o','mus-zero.exe'],
      [worker.cc.with_name('clang++.exe'),'-std=c++20','-O0','-I',mo,'mo.cpp',*sorted(mo.rglob('*.cpp')),'-o','mo-zero.exe']]
    for cmd in commands:
        worker.guard()
        subprocess.run(cmd,cwd=HERE,check=True,timeout=90,capture_output=True)


def main():
    before=load_old()
    cases=[(op,dst,cc) for op in (0x80c1,0x81c1)
           for dst in (0,1,42,0x7fffffff,0x80000000,0xffffffff)
           for cc in (0,31)]
    prompts=[f"68000 {'DIVU' if op==0x80c1 else 'DIVS'}.W src=0 dst=0x{dst:08x}" for op,dst,_ in cases]
    assert all(before.lookup_div(q) is None for q in prompts)
    assert all('exceção 5' in candidate.lookup_div(q)['answer'] for q in prompts)
    normal=[f"68000 {op}.W src={src} dst=0x{dst:08x}" for op in ('DIVU','DIVS')
            for src in (1,2,32767,32768,65535) for dst in (0,1,65536,0x80000000,0xffffffff)]
    assert all(before.lookup_div(q)==candidate.lookup_div(q) for q in normal)
    data=''.join(f'{op:x} {dst:x} 0 {cc:x}\n' for op,dst,cc in cases).encode()
    compile_probes()
    results={}
    for name in ('mus-zero.exe','mo-zero.exe'):
        worker.guard()
        rows=subprocess.check_output([HERE/name],input=data,timeout=8).splitlines()
        assert len(rows)==len(cases)
        for (_,dst,cc),row in zip(cases,rows):
            d,s,a,b,pc,flags=map(lambda x:int(x,16),row.split())
            assert (d,s,a,b,pc)==(dst,0,1024,1280,0x1400), (name,row)
            assert flags&16==cc&16
        results[name]=len(rows)
    report=dict(before_zero=0,after_zero=len(prompts),unchanged_nonzero=len(normal),vector5=results)
    (HERE/'zero-report.json').write_text(json.dumps(report),encoding='utf8')
    print(json.dumps(report))


if __name__=='__main__':
    main()
