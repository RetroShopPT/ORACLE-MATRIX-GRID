"""Compare C arithmetic and (optionally) actual ARM64 code on synthetic verification inputs."""
import argparse,hashlib,json,random,subprocess,tempfile,time
from pathlib import Path
from move_byte import solve
def run(cc,arm):
    rng=random.Random(68000)
    cases=[(d,0xdeadbe00+b,ccr) for d in (0x123456ff,0,0xffffffff) for b in range(256) for ccr in range(32)]
    cases.extend((rng.getrandbits(32),rng.getrandbits(32),rng.randrange(32)) for _ in range(128))
    data="".join("%d %d %d\n"%c for c in cases).encode()
    expected="".join("%d %d\n"%solve(*c) for c in cases).encode()
    here=Path(__file__).parent
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        result={}
        for name in (["reference","arm64"] if arm else ["reference"]):
            exe=Path(tmp)/(name+".exe")
            subprocess.run([cc,"-std=c11","-Wall","-Wextra","-Werror","-O2",str(here/(name+".c")),"-o",str(exe)],check=True,timeout=30)
            t=time.perf_counter();out=subprocess.check_output([str(exe)],input=data,timeout=15).replace(b"\r\n",b"\n")
            assert out==expected,name
            result[name]={"cases":len(cases),"elapsed_ms":round((time.perf_counter()-t)*1000,3),"sha256":hashlib.sha256(out).hexdigest()}
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--cc",default="cc");p.add_argument("--arm",action="store_true")
    args=p.parse_args();print(json.dumps(run(args.cc,args.arm),sort_keys=True))
