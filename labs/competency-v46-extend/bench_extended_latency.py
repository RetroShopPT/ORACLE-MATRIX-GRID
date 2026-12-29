"""Paired synthetic route latency; baseline source must be pinned PR #78.
No model inference, training, or production routing.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import random
import statistics
import time
from math import ceil

BASELINE_SHA256 = "4644b61e2fdd52e689902e60f99785ef001668cd63b2191d49ab19544c449333"
BASELINE_COMMIT = "bd01e2ab8c4112eb37231b735e82ad5f948072a2"


def load(path, name, pin=None):
    if pin and hashlib.sha256(path.read_bytes()).hexdigest() != pin:
        raise ValueError("baseline_pin_mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows():
    rng = random.Random(2026122819)
    supported = []
    for op in ("ADDX", "SUBX"):
        for n, size in ((8, "B"), (16, "W"), (32, "L")):
            for x in (0, 1):
                for z in (0, 1):
                    h = 1 << (n - 1)
                    mask = (1 << n) - 1
                    pairs = {(mask,0),(0,0),(h,h-1),(h-1,0),(0,h),(mask,mask)}
                    while len(pairs) < 32:
                        pairs.add((rng.getrandbits(n), rng.getrandbits(n)))
                    for a,b in sorted(pairs):
                        supported.append(f"M68K {op}.{size} SRC=0X{a:X} DST=0X{b:X} X={x} Z={z}")
    assert len(supported) == len(set(supported)) == 768
    # Retain exactly the previous 768 requested operations. Also measure a
    # fixed mixed workload of supported, legacy and invalid requests.
    mixed = list(supported)
    for i in range(384):
        mixed.append(f"M68K ADD.W SRC={i} DST=7")
        mixed.append(f"M68K SUBX.B SRC={256+i} DST=0 X=0 Z=1")
    rng.shuffle(mixed)
    return {"supported": supported, "mixed": mixed}


def evaluate(baseline, candidate=None, rounds=31, guard=lambda: None):
    fallback = lambda _: {"route": "legacy_sentinel", "answer": None}
    funcs = {"baseline": lambda q: baseline.experimental_route(q, fallback)}
    if candidate is not None:
        funcs["candidate"] = lambda q: candidate.experimental_route(q, fallback)
    result = {}
    for key, queries in rows().items():
        guard()
        expected = [funcs["baseline"](q) for q in queries]
        # Pin the outputs, not the mere count: exact equality includes
        # response metadata, formatting, and safe fallback.
        encoded = json.dumps(expected, sort_keys=True, separators=(",",":")).encode()
        digest = hashlib.sha256(encoded).hexdigest()
        samples = {k: [] for k in funcs}
        for fn in funcs.values():
            assert [fn(q) for q in queries] == expected
        for i in range(rounds):
            guard()
            order = tuple(funcs) if i % 2 == 0 else tuple(reversed(funcs))
            for name in order:
                t = time.perf_counter_ns()
                got = [funcs[name](q) for q in queries]
                samples[name].append((time.perf_counter_ns()-t)/1e6)
                assert got == expected
        result[key] = {"queries": len(queries), "exact_tool_outputs": sum(o["route"]=="experimental_extended_ccr" for o in expected),
                       "output_sha256": digest, "rounds": rounds,
                       "metrics": {name: {"p50_ms": statistics.median(v), "p95_ms": sorted(v)[ceil(.95*len(v))-1],
                                           "samples_ms": v} for name,v in samples.items()}}
    return {"scope":"synthetic_route_latency_only", "baseline_commit": BASELINE_COMMIT,
            "python":platform.python_version(), "arch":platform.machine(),
            "system":platform.system(), "results": result, "model_learning":False,
            "production_changed":False}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--candidate", type=Path)
    p.add_argument("--rounds", type=int, default=31, choices=(15,31,51))
    args=p.parse_args()
    base=load(args.baseline,"baseline_extended", BASELINE_SHA256)
    cand=load(args.candidate,"candidate_extended") if args.candidate else None
    print(json.dumps(evaluate(base,cand,args.rounds), sort_keys=True, indent=2))

if __name__=="__main__":
    main()
