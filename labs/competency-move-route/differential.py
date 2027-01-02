"""Independent C differential, public synthetic regression only; optional frozen local evaluation."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path
from exact_move_byte_route import answer
from move_byte import prompt,parse
HERE=Path(__file__).parent
def run(cc,manifest=None):
    rows=[[(0xfedcba00|((b+c)&255)),0x65432100|b,c] for b in range(256) for c in range(32)]
    expected_count=len(rows)
    frozen_hash=None
    if manifest:
        f=json.loads(Path(manifest).read_bytes());frozen_hash=hashlib.sha256(json.dumps(f["rows"],sort_keys=True).encode()).hexdigest()
        assert f["admitted"] is False and f["overlap"]==0 and frozen_hash==f["sha256"] and len(f["rows"])==16
        rows+=f["rows"]
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        exe=Path(tmp)/"ref.exe"
        subprocess.run([cc,"-std=c11","-Wall","-Wextra","-Werror","-O2",HERE/"reference.c","-o",exe],check=True,timeout=30)
        raw=subprocess.check_output([exe],input="".join("%d %d %d\n"%tuple(r) for r in rows).encode(),timeout=8)
    expected=[tuple(map(int,l.split())) for l in raw.decode().splitlines()]
    assert len(expected)==len(rows)
    got=[parse(answer(prompt(*r))) for r in rows]
    assert got==expected
    if manifest:assert expected[-16:]==[tuple(x) for x in f["expected"]]
    result=dict(synthetic_unique=expected_count,frozen_count=len(rows)-expected_count,passed=len(rows),holdout_sha256=frozen_hash,training=False)
    print(json.dumps(result),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--cc",required=True);p.add_argument("--manifest");a=p.parse_args();run(a.cc,a.manifest)
