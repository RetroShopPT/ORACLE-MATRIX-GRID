from olie52 import BASE, STAMP, digest, source
import random
import subprocess
import tempfile
from pathlib import Path

root = BASE.parents[1]
cc, = (root/'toolchains').glob('llvm-mingw-*/bin/clang.exe')
rng = random.Random(52)
with tempfile.TemporaryDirectory(dir=BASE) as folder:
    tmp = Path(folder)
    code = []
    tests = []
    count = 0
    for bits in (16, 32):
        n = 1 << bits
        edges = [0, 1, n//2-1, n//2, n-2, n-1]
        pairs = [(a,b) for a in edges for b in edges]
        pairs.extend((rng.randrange(n),rng.randrange(n)) for _ in range(2048))
        for op in ('carry','borrow'):
            code.append(source(op,bits))
            for a,b in pairs:
                result = int(a+b>=n if op=='carry' else a-b<0)
                tests.append(f'{bits} {int(op=="carry")} {a} {b} {result}\n')
                count += 1
    code.append(r"""
#include <stdio.h>
int main(void) {
    unsigned bits, add, a, b;
    int expected, seen=0;
    while(scanf("%u%u%u%u%d",&bits,&add,&a,&b,&expected)==5) {
        int got = bits==16 ? (add ? carry16(a,b) : borrow16(a,b))
                           : (add ? carry32(a,b) : borrow32(a,b));
        if(got!=expected) return 1;
        seen++;
    }
    printf("%d",seen);
    return 0;
}
""")
    for bad in (True,False):
        s = '\n'.join(code)
        if bad:
            s = s.replace(' < a;', ' <= a;')
        (tmp/'test.c').write_text(s,'ascii')
        subprocess.run([str(cc),'-std=c17','-Wall','-Werror','test.c','-o','test.exe'],cwd=tmp,check=True,timeout=30)
        r = subprocess.run([str(tmp/'test.exe')],input=''.join(tests),text=True,capture_output=True,timeout=10)
        if (bad and r.returncode!=1) or (not bad and (r.returncode or r.stdout!=str(count))):
            raise RuntimeError('validation failed')
    print(count,'passed, faulty variant detected')
stamp = STAMP.with_suffix('.tmp')
stamp.write_bytes(digest().encode())
stamp.replace(STAMP)

