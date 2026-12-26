"""Same synthetic payload, direct versus staged publication; no model."""
import json
import math
import os
from pathlib import Path
import platform
import sys
import tempfile
import time
from test_publication import OBJ, ALT, DATA, direct, run_child
import publish_once as pub


def percentile(values, p):
    return round(sorted(values)[math.ceil(len(values)*p)-1], 3)


def benchmark(root):
    # Each child exits abruptly before completion. Compare the same two
    # fault points, four repetitions apiece, using fresh synthetic names.
    crashes = {}
    repeats = 4
    for variant, publish in (("baseline", direct), ("candidate", pub.publish_json_once)):
        broken = absent = retry = retained = 0
        for mode in ("empty", "prefix"):
            for i in range(repeats):
                dst=root/f"{variant}-{mode}-{i}.json"
                run_child(variant, mode, dst)
                if dst.exists():
                    try:
                        json.loads(dst.read_bytes())
                    except (ValueError, UnicodeError):
                        broken += 1
                else:
                    absent += 1
                try:
                    publish(dst, ALT)
                    assert dst.read_bytes() == pub.encode(ALT)
                    retry += 1
                except FileExistsError:
                    retained += 1
        crashes[variant] = dict(cases=2*repeats, corrupt_final_names=broken,
                                absent_final_names=absent, successful_retries=retry,
                                existing_names_refused=retained)
    times = {v: [] for v in ("baseline", "candidate")}
    writers = {"baseline":direct, "candidate":pub.publish_json_once}
    for i in range(32):
        order=("baseline","candidate") if i%2==0 else ("candidate","baseline")
        for v in order:
            dst=root/f"{v}-ok-{i}.json"
            begin=time.perf_counter_ns()
            writers[v](dst,OBJ)
            times[v].append((time.perf_counter_ns()-begin)/1e6)
            assert dst.read_bytes()==DATA
    return dict(python=platform.python_version(), system=platform.system(),
                payload_bytes=len(DATA),crashes=crashes,
                successful_writes_each=32,
                latency_ms={v:{"p50":percentile(t,.5),"p95":percentile(t,.95)}
                            for v,t in times.items()},
                residual_pending_names=len(list(root.glob("*.pending"))),
                scope="synthetic process exit and local publication; not power loss, model latency or GRID dispatch")


if __name__=="__main__":
    # Explicit caller-supplied parent ensures the same target filesystem.
    parent=Path(sys.argv[1]).resolve()
    if not parent.is_dir():
        raise ValueError("isolated parent must exist")
    with tempfile.TemporaryDirectory(prefix="publication-bench-",dir=parent) as tmp:
        result=benchmark(Path(tmp))
    print(json.dumps(result,sort_keys=True))
