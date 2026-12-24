"""Synthetic differential code tests; not a model holdout."""
import argparse,random,subprocess,tempfile,platform,json
from pathlib import Path
from block import solve
p=argparse.ArgumentParser();p.add_argument("--cc",default="cc");a=p.parse_args()
rng=random.Random(470201); edges=(0,1,2,127,128,255,256,65535,65536,0x7fffffff,0x80000000,0xfffffffe,0xffffffff)
rows=list(dict.fromkeys([(x,y) for x in edges for y in edges]+[(rng.getrandbits(32),rng.getrandbits(32)) for _ in range(4096)]))
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/"ref.exe"
    subprocess.run([a.cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",str(Path(__file__).with_name("reference.c")),"-o",str(exe)],check=True,timeout=30)
    raw=subprocess.check_output([str(exe)],input="".join("%d %d\n"%tuple(r) for r in rows).encode(),timeout=15)
want=[tuple(map(int,l.split())) for l in raw.decode().splitlines()]
assert want==[solve(*r) for r in rows]
print(json.dumps(dict(unique=len(rows),correct=len(rows),arch=platform.machine(),native_asm=platform.machine().lower() in ("arm64","aarch64"))))
