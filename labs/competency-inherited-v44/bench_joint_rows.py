"""Synthetic practice and legacy reconciliation, no use of real corpora."""
import json
from time import perf_counter_ns

import bench_legacy_rows as history
import bench_practice_rows as practice
from legacy_rows import checked_legacy_snapshot
from practice_rows import checked_practice_snapshot


def fixture(extra=0):
    packs, streams, pins, digests = practice.fixture()
    rows, keys = history.fixture()
    raw = history.encode(rows)
    streams["legacy"] = keys
    # Extra pinned projections only. No claims about their source labels.
    streams["earlier"] = [("m68k", "add.b-c", n // 256, n % 256)
                          for n in range(extra)]
    for name in ("earlier", "legacy"):
        data = streams[name]
        pins[name] = (len(data), practice.digest(practice.encode([name, data])))
    return packs, digests, raw, history.digest(raw), streams, pins


def separate(packs, digests, raw, expected, streams, pins):
    first = checked_practice_snapshot(packs, streams, pins, digests)
    second = checked_legacy_snapshot(raw, streams, pins, expected)
    if first != second:
        raise ValueError("inconsistent snapshots")
    return first


def joint(packs, digests, raw, expected, streams, pins):
    from legacy_rows import checked_joint_snapshot
    return checked_joint_snapshot(packs, digests, raw, expected, streams, pins)


def faults(args):
    packs, digests, raw, expected, streams, pins = args
    for name in ("m68k", "arm64", "legacy"):
        for i in range(96 if name == "legacy" else 30):
            if name == "legacy":
                rows = [json.loads(line) for line in raw.splitlines()]
            else:
                pack = json.loads(packs[name])
                rows = pack["rows"]
            rows[i]["answer"] = str(int(rows[i]["answer"]) ^ 1)
            if name == "legacy":
                changed = history.encode(rows)
                yield name, (packs, digests, changed, history.digest(changed), streams, pins)
            else:
                changed = practice.encode(pack)
                yield name, ({**packs, name: changed},
                             {**digests, name: practice.digest(changed)}, raw, expected,
                             streams, pins)


def score(fn, args):
    snapshot = fn(*args)
    if snapshot != {k: tuple(v) for k, v in args[-2].items()}:
        raise AssertionError("incorrect control")
    blocked = dict(m68k=0, arm64=0, legacy=0)
    for name, bad in faults(args):
        try:
            fn(*bad)
        except ValueError as exc:
            if not str(exc).startswith(("invalid legacy row or answer at line ",
                                        "incorrect destination")):
                raise
            blocked[name] += 1
    return blocked


def paired(args, pairs=200):
    times = {separate: [], joint: []}
    for i in range(pairs + 4):
        order = (separate, joint) if i % 2 else (joint, separate)
        results = []
        for fn in order:
            start = perf_counter_ns()
            snapshot = fn(*args)
            elapsed = perf_counter_ns() - start
            results.append(snapshot)
            if i >= 4:
                times[fn].append(elapsed)
        if results[0] != results[1]:
            raise AssertionError("different results")
    return {fn.__name__: {f"p{q}": sorted(values)[(q*pairs-1)//100] / 1000
                          for q in (50, 95, 99)} for fn, values in times.items()}


if __name__ == "__main__":
    small = fixture()
    print(json.dumps(dict(rejected={f.__name__: score(f, small) for f in (separate, joint)},
                          pairs=200, batch_us=paired(small),
                          batch_with_1024_extra_us=paired(fixture(1024)))))
