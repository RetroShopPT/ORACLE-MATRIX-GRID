"""Measure joint score-field coverage; synthetic fixtures only."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import platform
import sys
import tempfile
import time
import types
from unittest.mock import patch

from bench_hourly_batch import HOURS, ONE_HOUR, fixture, quantiles, validate
from bench_hourly_membership import report
import hourly_batch_membership as current

KEYS = ("total", "baseline", "candidate", "regressions")
PINNED = {
    "hourly_membership.py": "b954cbf121de24dc62d766b5490de43147e70c24",
    "hourly_batch_membership.py": "7aaab895c120a1cf8a0d69420b1b362dc0db414b",
}


def pinned_batch(folder):
    modules = []
    for name, digest in PINNED.items():
        raw = (folder/name).read_bytes()
        if hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() != digest:
            raise ValueError("parent blob mismatch")
        mod = types.ModuleType(name[:-3])
        with patch.dict(sys.modules, {"hourly_membership": modules[0]} if modules else {}):
            exec(compile(raw, name, "exec"), mod.__dict__)
        modules.append(mod)
    return modules[-1]


def group(mask, values):
    return {k: v for i, (k, v) in enumerate(zip(KEYS, values)) if mask & (1 << i)}


def expected_coverage(groups):
    # Independent reference: group by actual set of non-null fields.
    buckets = {}
    complete = []
    for g in groups:
        present = frozenset(k for k in KEYS if g.get(k) is not None)
        code = "".join("1" if k in present else "0" for k in KEYS)
        buckets[code] = buckets.get(code, 0) + 1
        if present == frozenset(KEYS):
            complete.append(g)
    return {"reports_by_mask": buckets, "complete_reports": len(complete),
            "complete_report_sums": {k: sum(g[k] for g in complete) for k in KEYS}
                if complete else None,
            "all_reports_complete": bool(groups) and len(complete) == len(groups)}


def witness(batch, candidate):
    """Two reports, all 256 ordered pairs of presence masks; both splits."""
    matched = total = legacy_collisions = 0
    signatures = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for i in range(2):
            (root/str(i)).mkdir()
        for a,b in itertools.product(range(16), repeat=2):
            g = [group(a,(4,3,2,1)), group(b,(4,3,2,1))]
            for i, obj_group in enumerate(g):
                obj = report(HOURS[0].isoformat())
                obj["scores"] = {"validation": obj_group, "test": g[1-i]}
                (root/str(i)/"report.json").write_text(json.dumps(obj))
            expected = expected_coverage(g)
            for requested in (HOURS[:1],HOURS[:2]):
                result=batch.scan_hours(root,requested,**({"include_score_coverage":True} if candidate else {}))[HOURS[0]]
                for split in ("validation","test"):
                    exact = result.get("score_coverage",{}).get(split) == expected
                    matched += exact
                    total += 1
                if len(requested)==1:
                    sig=tuple(sorted(result["scores"].items()))
                    target=json.dumps(expected,sort_keys=True)
                    if sig in signatures and signatures[sig] != target:
                        legacy_collisions += 1
                    signatures.setdefault(sig,target)
    return {"matching_coverage":matched,"checked_split_paths":total,
            "ordered_mask_pairs":256,"legacy_aggregate_collisions":legacy_collisions}


def measure(folder, rounds, baseline_only):
    old=pinned_batch(folder)
    arms=[("baseline",old,False)] if baseline_only else [
        ("baseline",old,False),("candidate",current,True)]
    result={"environment":{"system":platform.system(),"arch":platform.machine(),
                "python":platform.python_version(),"grid_node":False},
            "rounds":rounds,"witness":{},"scenarios":{}}
    for name,batch,candidate in arms:
        result["witness"][name]=witness(batch,candidate)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        expected=fixture(root)
        result["fixture_manifest_sha256"]=hashlib.sha256(json.dumps(
            {k.isoformat():v for k,v in expected.items()},sort_keys=True).encode()).hexdigest()
        for label,request in (("one_hour",HOURS[:1]),("six_hours",HOURS)):
            timings={a[0]:[] for a in arms}
            exact=None
            for i in range(rounds):
                for name,batch,candidate in (arms if i%2==0 else arms[::-1]):
                    start=time.perf_counter_ns()
                    got=batch.scan_hours(root,request,**({"include_score_coverage":True} if candidate else {}))
                    timings[name].append((time.perf_counter_ns()-start)/1e6)
                    validate(got,expected,request)
                    if candidate:
                        for row in got.values():
                            coverage=row.pop("score_coverage")
                            assert {k: v["reports_by_mask"] for k,v in coverage.items()} == {
                                "validation":{"1111":64},"test":{"1111":64}}
                            for split in coverage:
                                assert coverage[split]["complete_report_sums"] == {
                                    k:row["scores"][f"{split}_{k}"] for k in KEYS}
                    if exact is None:
                        exact=got
                    assert got==exact
            result["scenarios"][label]={name:dict(quantiles(samples),exact_rounds=rounds,
                exact_members=len(request)*64) for name,samples in timings.items()}
    return result


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline-dir",type=Path,required=True)
    p.add_argument("--rounds",type=int,default=21)
    p.add_argument("--baseline-only",action="store_true")
    args=p.parse_args()
    if not __debug__ or not 1<=args.rounds<=31:
        p.error("assertions and bounded rounds required")
    print(json.dumps(measure(args.baseline_dir,args.rounds,args.baseline_only),indent=2,sort_keys=True))
