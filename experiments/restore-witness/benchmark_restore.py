"""Small alternating paired timing on the exact same synthetic valid fixture."""
import math
import statistics
import time
from test_restore_witness import RestoreTests
from restore_witness import rehearse, verified_archive

def main():
    t = RestoreTests()
    t.setUp()
    try:
        pin = t.write(t.entries)
        a, b = [], []
        def old():
            verified_archive(t.path, pin)
        def new():
            with rehearse(t.path, pin, t.manifest, scratch_parent=t.scratch):
                pass
        for i in range(50):
            order = ((old,a),(new,b)) if i%2==0 else ((new,b),(old,a))
            for fn, samples in order:
                start = time.perf_counter_ns()
                fn()
                samples.append((time.perf_counter_ns()-start)/1e6)
        def stats(vals):
            return round(statistics.median(vals),4), round(sorted(vals)[math.ceil(.95*len(vals))-1],4)
        print("archive bytes", t.path.stat().st_size, "samples per path", len(a))
        print("hash-only p50/p95 ms", stats(a), "rehearsal p50/p95 ms", stats(b))
    finally:
        t.doCleanups()

if __name__ == "__main__":
    main()
