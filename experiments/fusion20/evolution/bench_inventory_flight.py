"""Synthetic inventory contention. No server, customer data or model calls."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from math import ceil
from threading import Barrier, Lock
from time import perf_counter_ns, sleep

from inventory_flight import read_direct

WIDTH = 8
BURSTS = 24
DELAY_MS = 5


def run(direct_only=False):
    if not direct_only:
        from inventory_flight import InventoryReader
    report = {}
    for serialized in (True, False):
        calls = 0
        counter = Lock()
        service = Lock() if serialized else nullcontext()

        def fetch():
            nonlocal calls
            with counter:
                calls += 1
            with service:
                sleep(DELAY_MS / 1000)
                return {"models": [{"name": "example", "size": 7}]}

        readers = {"direct": lambda: read_direct(fetch)}
        if not direct_only:
            readers["shared"] = InventoryReader(fetch, wait_seconds=2).read
        samples = {name: [] for name in readers}
        counts = dict.fromkeys(readers, 0)
        with ThreadPoolExecutor(max_workers=WIDTH) as pool:
            for index in range(BURSTS):
                order = list(readers)
                if index % 2:
                    order.reverse()
                for name in order:
                    barrier = Barrier(WIDTH, timeout=5)

                    def measure(read):
                        barrier.wait()
                        start = perf_counter_ns()
                        result = read()
                        elapsed = perf_counter_ns() - start
                        if result != (("example", 7),):
                            raise ValueError("unexpected snapshot")
                        return elapsed

                    before = calls
                    samples[name].extend(pool.map(measure, [readers[name]] * WIDTH))
                    counts[name] += calls - before
        section = report["serial" if serialized else "parallel"] = {}
        for name, durations in samples.items():
            durations.sort()
            section[name] = dict(
                requests=len(durations), calls=counts[name],
                **{f"p{q}_ms": round(durations[ceil(q * len(durations) / 100) - 1]
                                     / 1e6, 3) for q in (50, 95, 99)})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--direct-only", action="store_true")
    print(json.dumps(run(parser.parse_args().direct_only), sort_keys=True))
