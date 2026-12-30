"""Measure both views of the same coverage audit with fixed input slices."""
import json
from time import perf_counter_ns

from ext_coverage import coverage
from test_ext_exposure import sample


def compare(**inputs):
    result = {}
    timings = {"word": [], "context": []}
    for i in range(32):
        for label in list(timings)[::1 if i % 2 == 0 else -1]:
            start = perf_counter_ns()
            report = coverage(**inputs, controlled=(label == "context"))
            elapsed = perf_counter_ns() - start
            if i:
                timings[label].append(elapsed)
            if label == "context":
                counts = {}
                for split in ("validation", "test"):
                    counts[split] = report[split].pop("sign_pair_context")
                    if sum(counts[split].values()) != report[split]["remaining"]["sign_pairs"]:
                        raise ValueError("pair count mismatch")
                if result.setdefault("pairs", counts) != counts:
                    raise ValueError("unstable counts")
            if result.setdefault("baseline", report) != report:
                raise ValueError("original coverage changed")
    result["ms_p50_p95"] = {name: [round(sorted(seq)[k]/1e6, 3) for k in (15, 29)]
                            for name, seq in timings.items()}
    return result


if __name__ == "__main__":
    print(json.dumps(compare(train=[sample(101)],
                             validation=[sample(5), sample(0x8005, y=1)],
                             test=[sample(9), sample(0x8009)],
                             practice=[], reserved=[], diagnostic_words=[])))
