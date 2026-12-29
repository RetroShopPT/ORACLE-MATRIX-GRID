"""Reproduce the legacy PR #11 comparison with a pinned, separately supplied file.
The published test cases are synthetic evaluation-only, not a training bank.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import random
import shutil
import statistics
import tempfile
import time

from extended_ccr import experimental_route
from test_extended_ccr import CCRTests

SOURCE_SHA256="21bf41dc9e0ace2dfde15c67ff82fdc56b783aa2d88c9ad73da96e4f64a84788"
SOURCE_COMMIT="3115fba5a49d33c158706196cc89598f7415e045"


def make_queries():
    rng=random.Random(2026122819)
    rows=[]
    for op in ("ADDX","SUBX"):
        for n,size in ((8,"B"),(16,"W"),(32,"L")):
            for x in (0,1):
                for z in (0,1):
                    h=1<<(n-1); mask=(1<<n)-1
                    pairs={(mask,0),(0,0),(h,h-1),(h-1,0),(0,h),(mask,mask)}
                    while len(pairs)<32:
                        pairs.add((rng.getrandbits(n),rng.getrandbits(n)))
                    for a,b in sorted(pairs):
                        q=f"M68K {op}.{size} SRC=0X{a:X} DST=0X{b:X} X={x} Z={z}"
                        ref=CCRTests.lib.reference(op=="SUBX",n,a,b,x,z)
                        r=ref&0xffffffff
                        flags=tuple((ref>>(32+k))&1 for k in (4,3,2,1,0))
                        expected=f"{op}.{size} dst=0x{r:0{n//4}X} | "+" ".join(f"{f}={v}" for f,v in zip("XNZVC",flags))
                        rows.append((q,expected))
    assert len({q for q,_ in rows})==len(rows)
    return rows


def timing(fn,rows,expected_ok):
    output=[fn(q) for q,_ in rows]
    exact=sum(o is not None and o["answer"]==e for o,(_,e) in zip(output,rows))
    assert exact==expected_ok
    return {"exact":exact,"abstentions":sum(o is None for o in output),"samples_ms":[]}


def main(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==SOURCE_SHA256
    with tempfile.TemporaryDirectory() as td:
        copy=Path(td)/"olie50.py"; shutil.copyfile(path,copy)
        spec=importlib.util.spec_from_file_location("legacy",copy)
        legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
        table=legacy.train(50)
        assert table["verified"]==147600
        legacy.STATE.write_text(json.dumps(table))
        CCRTests.setUpClass()
        try:
            rows=make_queries()
            funcs={"legacy":legacy.lookup,"candidate":lambda q:experimental_route(q,legacy.lookup)}
            metrics={k:timing(f,rows,0 if k=="legacy" else len(rows)) for k,f in funcs.items()}
            for i in range(15):
                for k in (("legacy","candidate") if i%2==0 else ("candidate","legacy")):
                    t=time.perf_counter_ns()
                    out=[funcs[k](q) for q,_ in rows]
                    metrics[k]["samples_ms"].append((time.perf_counter_ns()-t)/1e6)
                    assert sum(o is not None and o["answer"]==e for o,(_,e) in zip(out,rows))==metrics[k]["exact"]
            for d in metrics.values():
                ts=d["samples_ms"];d["p50_batch_ms"]=statistics.median(ts);d["p95_batch_ms"]=max(ts)
            rng=random.Random(119)
            legacy_cases=["M68K ADD.B src=1 dst=127","M68K SUB.W src=1 dst=0","M68K ADD.L src=1 dst=0xffffffff",
                          "M68K ADD.B src=256 dst=0","hello"]
            for op in ("ADD","SUB"):
                for n,size in ((8,"B"),(16,"W"),(32,"L")):
                    for _ in range(64):
                        legacy_cases.append(f"M68K {op}.{size} src={rng.getrandbits(n)} dst={rng.getrandbits(n)}")
            for q in legacy_cases:
                assert legacy.lookup(q)==experimental_route(q,legacy.lookup)
            print(json.dumps({"scope":"synthetic_deterministic_route_only","legacy_commit":SOURCE_COMMIT,
                              "legacy_file_sha256":SOURCE_SHA256,"python":platform.python_version(),
                              "machine":platform.machine(),"cases":len(rows),"paired_rounds":15,
                              "metrics":metrics,"legacy_regression_queries":len(legacy_cases),
                              "legacy_table_verified":table["verified"],"model_learning":False,
                              "production_changed":False},indent=2,sort_keys=True))
        finally:CCRTests.tearDownClass()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--legacy",type=Path,required=True)
    main(p.parse_args().legacy)
