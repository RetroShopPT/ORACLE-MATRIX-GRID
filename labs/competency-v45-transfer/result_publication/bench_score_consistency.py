"""Synthetic paired-count consistency qualification; never reads real reports."""
import argparse
import collections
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
import hourly_membership as current
import hourly_batch_membership as current_batch

PINNED = {
    # Git blob hashes of the parent (PR #53).
    "hourly_membership.py": "3221aa6f723901d788e92e5d6d07e770c72ee227",
    "hourly_batch_membership.py": "7aaab895c120a1cf8a0d69420b1b362dc0db414b",
}
KEYS = ("total", "baseline", "candidate", "regressions")


def pinned_modules(folder):
    modules = []
    for name, digest in PINNED.items():
        raw = (folder / name).read_bytes()
        if hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() != digest:
            raise ValueError("parent source differs from pinned blob")
        mod = types.ModuleType(name[:-3])
        # Batch pulls the original single-hour primitives, never candidate.
        with patch.dict(sys.modules, {"hourly_membership": modules[0]} if modules else {}):
            exec(compile(raw, name, "exec"), mod.__dict__)
        modules.append(mod)
    return tuple(modules)


def cases():
    """Enumerate possible pairs by the populations of four outcome cells.
    Project out unknowns (None), not zero. Known counts are 0..5. With
    unknown total, at most 10 rows suffice: at most 5 correct in each arm,
    or at most 5 regressions if both correctness counts are unknown.
    """
    values = (None, *range(6))
    universe = set(itertools.product(values, repeat=4))
    feasible = set()
    for both, lost, gained, neither in itertools.product(range(11), repeat=4):
        n = both+lost+gained+neither
        if n > 10:
            continue
        full = (n, both+lost, both+gained, lost)
        for mask in range(16):
            p = tuple(v if mask & (1<<i) else None for i,v in enumerate(full))
            if p in universe:
                feasible.add(p)
    return universe, feasible


def classify(module):
    all_cases, feasible = cases()
    out = collections.Counter()
    for case in sorted(all_cases, key=lambda x: tuple(-1 if k is None else k for k in x)):
        obj = report(HOURS[0].isoformat())
        obj["scores"] = {"test": dict(zip(KEYS, case))}
        raw = json.dumps(obj).encode()
        try:
            scores, domains = collections.Counter(), collections.Counter()
            module._record(obj, "synthetic", raw, scores, domains)
            accepted = True
        except ValueError:
            accepted = False
        key = ("valid_accepted" if accepted else "valid_rejected") if case in feasible else (
            "invalid_accepted" if accepted else "invalid_rejected")
        out[key] += 1
    return {k: out[k] for k in ("valid_accepted","valid_rejected","invalid_accepted","invalid_rejected")}


# One witness per distinct paired-count inconsistency, incl. a compensating
# healthy report that makes the sum appear feasible.
WITNESSES = (
    (4,5,4,0),    # baseline > total
    (4,4,5,0),    # candidate > total
    (4,1,1,5),    # regressions > total
    (4,1,1,2),    # regressions > baseline
    (4,3,3,2),    # regressions > total-candidate
    (4,3,1,1),    # too few regressions to explain the drop
    (None,3,1,1), # same relationship with unknown total
)
def witness(mod, batch):
    result = {}
    for split in ("validation","test"):
        for i, counts in enumerate(WITNESSES):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                bad = report(HOURS[1].isoformat())
                bad["scores"][split] = dict(zip(KEYS, counts))
                good = report(HOURS[1].isoformat())
                good["scores"][split] = dict(zip(KEYS,(20,8,8,4)))
                for name, obj in (("bad",bad),("good",good)):
                    p = root/name/"report.json"
                    p.parent.mkdir()
                    p.write_text(json.dumps(obj))
                for label, fn in (
                    ("single",lambda: mod.scan_hour(root,HOURS[1],HOURS[1]+ONE_HOUR)),
                    ("batch",lambda: batch.scan_hours(root,HOURS[:2])),
                ):
                    try:
                        fn()
                        status = "accepted"
                    except mod.ScanError as exc:
                        status = str(exc)
                    result[f"{split}_{i}_{label}"] = status
    return dict(collections.Counter(result.values()))


def measure(folder, rounds, baseline_only):
    old, old_batch = pinned_modules(folder)
    arms = [("baseline",old,old_batch)] if baseline_only else [
        ("baseline",old,old_batch),("candidate",current,current_batch)]
    result = {"environment":{"system":platform.system(),"arch":platform.machine(),
                  "python":platform.python_version(),"grid_node":False},
              "rounds":rounds,"hypothesis":"paired outcome counts must be feasible per report before aggregation",
              "enumeration":{},"scan_witnesses":{},"scenarios":{}}
    for name, mod, batch in arms:
        result["enumeration"][name] = classify(mod)
        result["scan_witnesses"][name] = witness(mod, batch)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        expected=fixture(root)
        result["fixture_manifest_sha256"]=hashlib.sha256(json.dumps(
            {k.isoformat():v for k,v in expected.items()},sort_keys=True).encode()).hexdigest()
        for label, requested in (("one_hour",HOURS[:1]),("six_hours",HOURS)):
            timings={a[0]:[] for a in arms}
            exact=None
            for i in range(rounds):
                for name, mod, batch in (arms if i%2==0 else arms[::-1]):
                    start=time.perf_counter_ns()
                    got=batch.scan_hours(root,requested)
                    timings[name].append((time.perf_counter_ns()-start)/1e6)
                    validate(got,expected,requested)
                    if exact is None:
                        exact=got
                    assert got==exact, "valid control result differs"
            result["scenarios"][label]={name:dict(quantiles(samples),exact_rounds=rounds,
                 exact_members=len(requested)*64) for name,samples in timings.items()}
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline-dir",type=Path,required=True)
    p.add_argument("--rounds",type=int,default=21)
    p.add_argument("--baseline-only",action="store_true")
    a=p.parse_args()
    if not __debug__ or not 1<=a.rounds<=31:
        p.error("assertions and bounded rounds required")
    print(json.dumps(measure(a.baseline_dir,a.rounds,a.baseline_only),indent=2,sort_keys=True))
