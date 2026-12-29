"""Measure the same full append path; fixtures are synthetic and evaluation-only."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import statistics
import tempfile
from time import perf_counter

from bench_verified_append_pin import fixture
from checkpoint_pins import AggregateAnchor, recover_pinned, capture_pin
from overlap_journal import verify_journal
from resumable_overlap import digest
from test_resume_directory import write_case
from test_preflight_append_pin import attempt, INVALID_CASES
import preflight_append_pin as candidate
import verified_append_pin as baseline

BASELINE_COMMIT = "700d7c299cda632a47d0b1174279eab51db83f05"
BASELINE_SHA256 = "d89ad4e8cd15b340a1219cf4828c5a58a18849a7b235eb76beb66bd965c4e664"


def metrics(samples):
    return dict(p50_ms=statistics.median(samples),
                p95_ms=sorted(samples)[(95*len(samples)+99)//100-1])


def run(rounds=21, reject_rounds=20):
    assert hashlib.sha256(Path(baseline.__file__).read_bytes()).hexdigest() == BASELINE_SHA256
    modules = (baseline, candidate)
    names = ("baseline", "candidate")
    snap, receipts = fixture()
    reduced = {name: [] for name in names}
    counts = {name: [] for name in names}
    pairs = []
    for i in range(rounds):
        outputs = {}
        for arm in ((0,1) if i % 2 == 0 else (1,0)):
            mod, name = modules[arm], names[arm]
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                j, a = root/"j", root/"a"
                j.mkdir(); a.mkdir()
                kw = dict(run_sha256="b"*64,
                    manifest_sha256=write_case(j,snap,receipts[:4])["manifest_sha256"],
                    anchor=AggregateAnchor(4,digest(receipts[3]),"c"*64))
                for n in (5,6):
                    (j/f"chunk-{n:04}.json").write_bytes(receipts[n-1])
                    capture_pin(snap,j,a,verified_count=n,verified_tip=digest(receipts[n-1]),**kw)
                calls = 0
                def guard():
                    nonlocal calls
                    calls += 1
                    if any((root/f"PAUSE-{k}").exists() for k in range(6)):
                        raise RuntimeError("pause")
                start = perf_counter()
                prefix = recover_pinned(snap,j,a,guard=guard,**kw)
                incremental = prefix.verifier.append(receipts[-1],digest(receipts[-1]),guard=guard)
                summary,pin = mod.append_and_capture(snap,j,a,previous_receipts=receipts[:-1],
                    receipt=receipts[-1],incremental_summary=incremental,guard=guard,**kw)
                final = recover_pinned(snap,j,a,guard=guard,**kw)
                reduced[name].append((perf_counter()-start)*1000)
                counts[name].append(calls)
                assert final.summary() == summary == verify_journal(snap,receipts,digest(receipts[-1]))
                outputs[name] = (summary,pin,final.tip)
        assert outputs["baseline"] == outputs["candidate"]
        pairs.append(outputs["baseline"])
    assert all(x == pairs[0] for x in pairs)
    rejection = {}
    for case in INVALID_CASES:
        rejection[case] = {n: dict(rejected=0,unchanged=0,orphan=0,pin=0,original_preserved=0,
                                  times=[]) for n in names}
        for i in range(reject_rounds):
            for arm in ((0,1) if i % 2 == 0 else (1,0)):
                with tempfile.TemporaryDirectory() as tmp:
                    t = perf_counter()
                    result = attempt(modules[arm],case,Path(tmp))
                    data = rejection[case][names[arm]]
                    data["times"].append((perf_counter()-t)*1000)
                    for key,value in result.items():
                        data[key] += int(value)
        for data in rejection[case].values():
            data.update(metrics(data.pop("times")))
    return dict(baseline_commit=BASELINE_COMMIT,baseline_sha256=BASELINE_SHA256,
                python=platform.python_version(),machine=platform.machine(),
                source_lines=len(snap.lines),pairs=rounds,reject_rounds=reject_rounds,
                valid={name:dict(**metrics(reduced[name]),guard_calls=sorted(set(counts[name])))
                       for name in names},
                identical_pin_summary_tip=True,rejection=rejection,
                rejection_timing_scope="fixture preparation + corruption + append + inventory",
                synthetic=True,training=False,clearance=False)


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--rounds",type=int,default=21)
    p.add_argument("--reject-rounds",type=int,default=20)
    a=p.parse_args()
    print(json.dumps(run(a.rounds,a.reject_rounds),sort_keys=True,indent=2))
