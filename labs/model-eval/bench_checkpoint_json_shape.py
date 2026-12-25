"""Paired SQLite reopen+begin microbenchmark; entirely synthetic, no inference."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import tempfile
import time

from probe_checkpoint import ProbeCheckpoint
from test_gpu_residency import COLD, FULL
from test_residency_contract import IDENT, SEED, Wire
from test_terminal_evidence import run
from model_probe import cases


def blob(path):
    raw=Path(path).read_bytes()
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def measure(base_path, pairs=8, samples=100):
    if blob(base_path)!="1f03e69a6d9475acf13a94e7dc81c2f9f7e00197":raise ValueError("baseline blob mismatch")
    spec=importlib.util.spec_from_file_location("baseline_checkpoint",base_path)
    base=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    before,after=base.ProbeCheckpoint,ProbeCheckpoint
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"synthetic.sqlite3"
        wire=Wire()
        report=run(path,wire,[COLD]+[FULL]*47)
        assert report["correct"]==24 and len(wire.calls)==24
        with after(path,IDENT) as cp:
            scope=json.loads(cp.db.execute("SELECT scope FROM meta").fetchone()[0])["probe"]
            expected=cp.db.execute("SELECT row_json FROM cases ORDER BY ordinal").fetchall()
        original=hashlib.sha256(path.read_bytes()).hexdigest()
        rows=cases(SEED)
        expected=[json.loads(r[0]) for r in expected]
        def reopen(cls):
            with cls(path,IDENT) as cp:
                return cp.begin(rows,scope)
        for cls in (before,after):
            assert reopen(cls)==expected
        timings={k:[] for k in ("baseline","candidate")}
        for i in range(pairs):
            order=[("baseline",before),("candidate",after)]
            if i%2:order.reverse()
            for name,cls in order:
                values=[]
                for _ in range(samples):
                    t=time.perf_counter_ns()
                    val=reopen(cls)
                    values.append((time.perf_counter_ns()-t)/1000)
                    assert val==expected
                timings[name].append((statistics.median(values),sorted(values)[int(.95*samples)-1]))
        assert hashlib.sha256(path.read_bytes()).hexdigest()==original
        return dict(rows=24,pairs=pairs,samples_per_variant=samples,
                    metric="reopen+begin_us",baseline_blob=blob(base_path),
                    medians={k:dict(p50=round(statistics.median(x[0] for x in v),3),
                                    p95=round(statistics.median(x[1] for x in v),3))
                             for k,v in timings.items()},
                    database_unchanged=True,additional_requests=0)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",required=True,type=Path)
    print(json.dumps(measure(p.parse_args().baseline),sort_keys=True))
