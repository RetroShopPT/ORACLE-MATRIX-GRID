"""OLIE 5.3. Trusted local Faithful checkout only. Never edit project sources."""
import hashlib, json, os, re, shutil, subprocess, tempfile, time
from pathlib import Path
import psutil

out = Path(__file__).resolve().parent
root = out.parent
src = root/'workspaces/AmigaRecompKit-Faithful-Win'
tools = root/'venv/Lib/site-packages/cmake/data/bin'
cc, = (root/'toolchains').glob('llvm-mingw-*/bin/clang.exe')
ninja = root/'venv/Scripts/ninja.exe'
rel = 'native/neo68k_schedule_alu.h'
os.environ['PATH'] = str(cc.parent)+os.pathsep+os.environ['PATH']


def guard():
    for d in (out,root,root/'olie-technical-v21',root/'olie-specialist-c68k-arm64-v1'):
        if (d/'PAUSE').exists():
            raise SystemExit('paused')
    if psutil.virtual_memory().available < 2**31 or shutil.disk_usage(out).free < 2**30 or psutil.cpu_percent(.25)>85:
        raise SystemExit('resources deferred')


def run(*cmd):
    p = subprocess.run(cmd,cwd=work,capture_output=True,timeout=100)
    if p.returncode:
        raise RuntimeError((p.stdout+p.stderr)[-600:])
    return p.stdout


def suite():
    guard()
    run(tools/'cmake.exe','-S','.','-B','build','-G','Ninja','-DCMAKE_C_FLAGS=-O2','-DCMAKE_MAKE_PROGRAM='+ninja.as_posix(),'-DCMAKE_C_COMPILER='+cc.as_posix())
    run(tools/'cmake.exe','--build','build','-j','2')
    result = run(tools/'ctest.exe','--test-dir','build','--output-on-failure','--no-tests=error')
    if not re.search(rb'100% tests passed(?:, 0 tests failed)? out of 4\s',result):
        raise ValueError(result[-400:])
    print('4/4 CTest passed',flush=True)


def classify(fn):
    (work/'check.c').write_text('#include <stdint.h>\n#include <stdio.h>\n'+fn+
        '\nint main(void){for(unsigned i=0;i<65536;i++)putchar(t2_imm_ccr(i)?49:48);return 0;}','ascii')
    run(cc,'-std=c11','-Wall','-Werror','check.c','-o','check.exe')
    bits = run(work/'check.exe')
    if len(bits)!=65536 or set(bits)!={48,49}:
        raise ValueError('bad trace')
    return {i for i,x in enumerate(bits) if x==49}


def main():
    guard()
    shutil.copytree(src/'native',work/'native')
    shutil.copy2(src/'CMakeLists.txt',work)
    path=work/rel
    original=path.read_text('utf8')
    match=re.search(r'static int t2_imm_ccr\(uint16_t op\)\s*\{[^{}]*\}',original)
    if not match:
        raise ValueError('signature changed')
    h=hashlib.sha256(Path(__file__).read_bytes())
    for file in sorted(work.rglob('*')):
        if file.is_file():
            h.update(file.relative_to(work).as_posix().encode())
            h.update(hashlib.sha256(file.read_bytes()).digest())
    stamp=h.hexdigest()
    previous=out/'candidate.json'
    if previous.exists():
        last=json.loads(previous.read_text('utf8'))
        if last.get('stamp')==stamp and 0<=time.time()-last['time']<86400:
            print('unchanged, audit not due')
            return
    suite()
    expected=classify(match[0])
    if expected!={0x3c,0x23c,0xa3c}:
        raise ValueError('reference changed, review')
    first=min(expected)
    mask=65535
    for op in expected:
        mask &= ~(first^op)
    excluded=set()
    history=[]
    for attempt in range(3):
        guard()
        expr=f'(op & 0x{mask:04x}u) == 0x{first & mask:04x}u'
        expr+=''.join(f' && op != 0x{x:04x}u' for x in sorted(excluded))
        fn='static int t2_imm_ccr(uint16_t op){\n    return '+expr+';\n}'
        got=classify(fn)
        history.append(sorted(got^expected))
        print('differences',history[-1],flush=True)
        if got==expected:
            break
        if expected-got or len(got-expected)>8:
            raise ValueError('no bounded fix')
        excluded.update(got-expected)
    else:
        raise ValueError('repair exhausted')
    path.write_text(original[:match.start()]+fn+original[match.end():],'utf8')
    suite()
    if (src/rel).read_text('utf8')!=original:
        raise ValueError('source changed')
    record=dict(stamp=stamp,time=time.time(),source=hashlib.sha256(original.encode()).hexdigest(),
                function=fn,differences=history,opcodes=65536,tests=4,production=False)
    tmp=out/'candidate.tmp'
    tmp.write_text(json.dumps(record),'utf8')
    tmp.replace(out/'candidate.json')
    print('verified',flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=out) as folder:
        work=Path(folder)
        main()

