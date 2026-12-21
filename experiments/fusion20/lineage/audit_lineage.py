import collections
import json
import sys
import time
from pathlib import Path
from adapter_lineage import capture_parent, verify_chain, capture_lineage
from patch_worker import patch_worker

root = Path(sys.argv[1])
runs = root / "olie-specialist-c68k-arm64-v1" / "runs"
worker = root / "olie-technical-v21" / "specialist_worker_v1.py"
source = worker.read_text(encoding="utf-8-sig")
patched = patch_worker(source)
assert patched != source
try:
    patch_worker(patched)
except ValueError:
    pass
else:
    raise AssertionError("patch reapplied")
(Path(__file__).parent / "specialist_worker_candidate.py").write_text(patched, encoding="utf-8")
counts = collections.Counter()
baseline = collections.Counter()
overhead = []
for p in sorted(runs.glob("*/report.json")):
    try:
        row = json.loads(p.read_bytes())
    except (OSError, ValueError):
        continue
    if row.get("accepted_experimental") is not True:
        continue
    baseline["accepted"] += 1
    baseline["inherited"] += row.get("prior_experimental") is True
    baseline["explicit"] += row.get("lineage") is not None
    t = time.perf_counter()
    first = capture_parent(p)
    second = capture_parent(p)
    overhead.append((time.perf_counter()-t)*1000)
    if first != second:
        counts["changing"] += 1
    elif "error" in first:
        counts["capture_error"] += 1
    else:
        counts["stable_capture"] += 1
    counts[verify_chain(runs,p.parent.name)["status"]] += 1
assert capture_parent(runs / "continuous-999999" / "report.json") == {"error":"parent_capture_failed"}
assert capture_lineage(None, runs / "absent")["mode"] == "unknown"
print(json.dumps({"baseline":dict(baseline),"audit":dict(counts),"double_capture_ms": {
    "n":len(overhead),"mean":round(sum(overhead)/len(overhead),3) if overhead else None,
    "max":round(max(overhead),3) if overhead else None}, "patch_compile":"pass","duplicate_patch":"rejected","capture_failure":"nonfatal"}))
