"""Synthetic report-copy audit benchmark; never read active model reports."""
import argparse
import collections
import datetime as dt
import hashlib
import itertools
import json
from pathlib import Path
import platform
import tempfile
import time
import types
from unittest.mock import patch
import sys

from bench_hourly_batch import HOURS, ONE_HOUR, quantiles
from bench_hourly_membership import report
import hourly_batch_membership as current

PINS = {
    "hourly_membership.py": "854556829f0a6b138f12ade61cf43722cfee8925",
    "hourly_batch_membership.py": "6db48b26f6344f98077e4cce65e06086d21caf31",
}
COUNTS = ("train_presentations", "optimizer_updates")
FLAGS = ("accepted_experimental", "adapter_saved", "promoted")


def pinned_batch(folder):
    modules = []
    for name, sha in PINS.items():
        raw = (folder/name).read_bytes()
        if hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() != sha:
            raise ValueError("parent blob mismatch")
        mod = types.ModuleType(name[:-3])
        with patch.dict(sys.modules, {"hourly_membership": modules[0]} if modules else {}):
            exec(compile(raw, name, "exec"), mod.__dict__)
        modules.append(mod)
    return modules[-1]


def raw_payload(hour, i):
    obj = report(hour.isoformat(), i)
    # Same batch fingerprint must NOT be interpreted as same report.
    obj["batch_split_sha256"] = {"train": "0"*64}
    obj.update(train_presentations=[None,0,80][i%3],
               optimizer_updates=[0,40,None][i%3],
               accepted_experimental=[False,True,None][i%3],
               adapter_saved=[None,True,False][i%3],
               promoted=False)
    obj["synthetic_fixture_id"] = i
    return json.dumps(obj, sort_keys=True).encode()


def expected(rows):
    # Independent reference groups raw byte strings, NOT reported hashes.
    buckets = collections.Counter(rows)
    repeated = []
    for payload, n in buckets.items():
        repeated.extend([json.loads(payload)]*(n-1))
    fields = {}
    for key in COUNTS+FLAGS:
        observed = [r[key] for r in repeated if r.get(key) is not None]
        fields[key] = {"known_occurrences": len(observed),
                       ("sum" if key in COUNTS else "true_occurrences"):
                           sum(observed) if observed else None}
    return {
        "report_records": len(rows),
        "distinct_payload_sha256": len(buckets),
        "repeated_hash_groups": sum(n>1 for n in buckets.values()),
        "records_in_repeated_groups": sum(n for n in buckets.values() if n>1),
        "repeat_occurrences": len(repeated),
        "repeat_occurrence_fields": fields,
    }


def witness(scan, opt_in):
    matched = checked = expected_repeated = detected_repeated = false_positives = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for i in range(4):
            (root/str(i)).mkdir()
        payloads = [raw_payload(HOURS[0], i) for i in range(4)]
        # 4^4 assignments include unique, repeated identical bytes, unknown,
        # observed-zero, and identical batch hashes with differing payload.
        for ids in itertools.product(range(4), repeat=4):
            rows = [payloads[i] for i in ids]
            target = expected(rows)
            for i, payload in enumerate(rows):
                (root/str(i)/"report.json").write_bytes(payload)
            for requested in (HOURS[:1], HOURS[:2]):
                result = scan(root, requested, include_score_coverage=True,
                    **({"include_payload_repetition":True} if opt_in else {}))
                got = result[HOURS[0]].get("payload_repetition")
                checked += 1
                matched += got == target
                actual_repeat = bool(got and got["repeat_occurrences"])
                expected_repeated += bool(target["repeat_occurrences"])
                detected_repeated += bool(target["repeat_occurrences"]) and actual_repeat
                false_positives += not target["repeat_occurrences"] and actual_repeat
                assert len(result[HOURS[0]]["reports"]) == 4
                if opt_in:
                    assert got == target
    return {"assignments":256, "paths_checked":checked, "exact_audits":matched,
            "paths_with_repeats":expected_repeated,
            "repeat_detected":detected_repeated,"false_positives":false_positives}


def fixture(root):
    by_hour = {hour: [] for hour in HOURS}
    manifest = {}
    for i in range(1024):
        bucket, offset = divmod(i,64)
        hour = HOURS[bucket] if bucket < 6 else HOURS[-1]+(bucket+1)*ONE_HOUR
        # 16 groups of 4 byte-identical records per hour.
        payload = raw_payload(hour, offset//4)
        name = f"synthetic-{i:04d}"
        folder = root/name
        folder.mkdir()
        (folder/"report.json").write_bytes(payload)
        if hour in by_hour:
            by_hour[hour].append(payload)
        manifest[name] = hashlib.sha256(payload).hexdigest()
    for i in range(5):
        (root/f"unfinished-{i}").mkdir()
    return by_hour, hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()


def measure(folder, rounds, baseline_only):
    old = pinned_batch(folder)
    arms = [("baseline", old.scan_hours, False)]
    if not baseline_only:
        arms += [("candidate", current.scan_hours, True)]
    result = {"environment":{"system":platform.system(),"arch":platform.machine(),
                  "python":platform.python_version(),"grid_node":False},
              "parent_blobs":PINS,"rounds":rounds,"witness":{},"scenarios":{}}
    for name, scan, flag in arms:
        result["witness"][name] = witness(scan, flag)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        by_hour, result["fixture_manifest_sha256"] = fixture(root)
        for label, request in (("one_hour", HOURS[:1]), ("six_hours", HOURS)):
            timings = {name:[] for name,_,_ in arms}
            exact = None
            for i in range(rounds):
                for name, scan, flag in (arms if i%2==0 else arms[::-1]):
                    t = time.perf_counter_ns()
                    got = scan(root,request,include_score_coverage=True,
                               **({"include_payload_repetition":True} if flag else {}))
                    timings[name].append((time.perf_counter_ns()-t)/1e6)
                    assert set(got) == set(request)
                    for h,row in got.items():
                        if flag:
                            assert row.pop("payload_repetition") == expected(by_hour[h])
                        assert len(row["reports"]) == 64
                        assert row["scanned_reports"] == 1024 and row["unfinished"] == 5
                        assert row["scan_completed"]
                        assert collections.Counter(r["report_sha256"] for r in row["reports"]) == (
                            collections.Counter(hashlib.sha256(p).hexdigest() for p in by_hour[h]))
                    if exact is None:
                        exact = got
                    assert got == exact
            result["scenarios"][label] = {name:dict(quantiles(samples),exact_rounds=rounds,
                report_records=len(request)*64) for name,samples in timings.items()}
        result["fixture_expected_one_hour"] = expected(by_hour[HOURS[0]])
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
