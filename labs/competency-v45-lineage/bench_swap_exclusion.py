"""Same rows, two overlap rules. No prompts or labels in output."""
import json
from time import perf_counter
from test_swap_exclusion import example
from v45_semantic_audit import keys
from swap_exclusion import audit_swap


def benchmark(n=4096):
    xs = list(range(1, n+1))
    sources = {"same": [example(x, 17) for x in xs],
               "inverse": [example(x * 65536, 29) for x in xs],
               "control": [example(x+n, 31) for x in xs]}
    start = perf_counter()
    known = {keys(example(x))[2] for x in xs}
    before = {name:sum(keys(row)[2] in known for row in rows) for name,rows in sources.items()}
    middle = perf_counter()
    report = audit_swap(xs, xs, sources)
    end = perf_counter()
    after = {name:sum(v.get("execute_"+d, 0) for d in ("direct","reverse"))
             for name,v in report["sources"].items()}
    assert before == {"same":n,"inverse":0,"control":0}
    assert after == {"same":n,"inverse":n,"control":0}
    print(json.dumps(dict(baseline=before, candidate=after,
                          elapsed_s=[middle-start,end-middle])))


if __name__ == "__main__":
    benchmark()
