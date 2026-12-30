"""Compare the previous per-split audit with joint EXT.L coverage."""
import json
from time import perf_counter_ns

from ext_exposure import exposure
from ext_coverage import coverage
from test_ext_exposure import sample


def baseline(train, validation, test, *, practice, reserved, diagnostic_words):
    results = {}
    for name, target in (("validation", validation), ("test", test)):
        old = exposure(train, target, practice=practice)
        results[name] = old["target_distinct"] - old["any_exposure"]["distinct"]
    return results


def compare(train, validation, test, *, practice, reserved, diagnostic_words):
    args = (train, validation, test)
    kwargs = dict(practice=practice, reserved=reserved, diagnostic_words=diagnostic_words)
    before = baseline(*args, **kwargs)
    after = coverage(*args, **kwargs)
    for split in before:
        stats = after[split]
        cuts = stats["removed"]
        if before[split] != stats["initial"] - cuts["training"] - cuts["practice"]:
            raise ValueError("per-split audit discrepancy")
    paths = (baseline, coverage)
    times = {fn.__name__: [] for fn in paths}
    for i in range(31):
        for fn in paths[::1 if i % 2 == 0 else -1]:
            start = perf_counter_ns()
            fn(*args, **kwargs)
            times[fn.__name__].append(perf_counter_ns() - start)
    return dict(before=before, after=after, ms_p50_p95={
        k: [round(sorted(v)[j] / 1e6, 3) for j in (15, 29)]
        for k, v in times.items()})


if __name__ == "__main__":
    print(json.dumps(compare([sample(7)], [sample(5), sample(0x8005), sample(6)],
                             [sample(6), sample(0x8000), sample(1)],
                             practice=[], reserved=[], diagnostic_words=[])))
