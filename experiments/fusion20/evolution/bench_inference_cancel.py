"""Compare two trusted local observer sources with the same cancellation fixture."""
import argparse
import gc
import importlib.util
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from test_inference_cancel import KINDS, simulate


def observer(source):
    spec = importlib.util.spec_from_file_location("phase", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.observe


def benchmark(baseline, candidate):
    versions = [observer(baseline), observer(candidate)]
    results = {}
    for name, site, kind in [("ok", None, KINDS[0]),
                             ("async", "execute", KINDS[0]),
                             ("thread", "execute", KINDS[1])]:
        samples = [[], []]
        for i in range(52):
            for j in (i % 2, 1 - i % 2):
                gc.collect()
                enabled = gc.isenabled()
                gc.disable()
                try:
                    start = perf_counter_ns()
                    for _ in range(200):
                        simulate(site, kind, versions[j])
                    batch = (perf_counter_ns() - start) / 200
                finally:
                    if enabled:
                        gc.enable()
                if i >= 2:
                    samples[j].append(batch)
        results[name] = [dict(p50_ns=round(median(t)), p95_ns=round(sorted(t)[47]))
                         for t in samples]
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path, help="trusted previous inference_phase.py")
    args = parser.parse_args()
    print(json.dumps(benchmark(args.baseline, Path(__file__).with_name("inference_phase.py"))))
