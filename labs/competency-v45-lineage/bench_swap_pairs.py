"""Reproducible fault injection. Counts are checks of evaluation integrity."""
from collections import Counter
import json
from time import perf_counter
from swap_pairs import build, verify, digest
from swap_exclusion import audit_swap
from test_swap_exclusion import example


def cases():
    for x in range(1,257):
        for fault in ("valid", "operand", "label", "order", "leak", "short"):
            rows = build([x])
            if fault == "operand":
                rows[1] = build([x+1])[1]
            elif fault == "label":
                rows[2]["answer"] = "1"
            elif fault == "order":
                rows[1], rows[2] = rows[2], rows[1]
            elif fault == "leak":
                rows[0]["prompt"] += " " + rows[0]["answer"]
            yield [x], rows, fault, len(rows[0]["answer"]) + int(fault != "short")


def compare(extra):
    counts = Counter()
    batch = list(cases())
    start = perf_counter()
    for xs, rows, fault, limit in batch:
        if audit_swap(xs, xs, {"train":[example(999)]})["flagged_pairs"]:
            raise AssertionError("unexpected source overlap")
        try:
            if extra:
                verify(xs, digest(xs), rows, lambda p,a:(40,len(a)), limit=limit, context=80)
        except ValueError:
            counts["detected" if fault != "valid" else "false_alarm"] += 1
        else:
            counts["missed" if fault != "valid" else "valid"] += 1
    return dict(counts, seconds=perf_counter()-start)


if __name__ == "__main__":
    a, b = compare(False), compare(True)
    assert a["missed"] == b["detected"] == 1280 and a["valid"] == b["valid"] == 256
    print(json.dumps([a,b]))
