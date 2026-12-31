"""Two reads in the reference vs guarded preparation. No models or real reports."""
import hashlib
import json
from ccr_evidence import prepare

REPORT, VECTORS = "report46.json", "vectors46.json"
DATA = json.dumps([[i, 0, 0, 0, 0, 0] for i in range(12800)]).encode()
LATER = DATA.replace(b"[0,", b"[1,", 1)


def report(data=DATA, **changes):
    fields = dict(ok=True, comparisons=64000, time=10, sha=hashlib.sha256(data).hexdigest())
    fields.update(changes)
    return json.dumps(fields).encode()


def baseline(read, warmup, build, clock):
    def verified():
        item = json.loads(read(REPORT))
        data = read(VECTORS)
        if not (item.get("ok") and item["comparisons"] == 64000
                and 0 <= clock() - item["time"] < 10800
                and hashlib.sha256(data).hexdigest() == item["sha"]):
            raise ValueError("unavailable")
        return json.loads(data)
    try:
        verified()
    except (OSError, ValueError, KeyError, TypeError):
        return "deferred"
    warmup()
    try:
        rows = verified()
    except (OSError, ValueError, KeyError, TypeError):
        return "failed"
    build(rows)
    return "prepared"


def scenario(method, transition, phase):
    files = {REPORT: report(), VECTORS: DATA}
    now = [11]
    def change(at):
        if phase != at:
            return
        if transition == "negative":
            files[REPORT] = b'{"ok":false}'
        elif transition == "expired":
            now[0] = 10810
        elif transition == "new_vectors":
            files[VECTORS] = LATER
        elif transition == "replacement":
            files.update({REPORT: report(LATER, time=11), VECTORS: LATER})
        elif transition == "broken":
            files[REPORT] = b'{'
        elif transition != "stable":
            raise ValueError(transition)
    def build(rows):
        change("build")
        return len(rows)
    return method(files.__getitem__, lambda: change("warmup"), build, lambda: now[0])


def benchmark():
    from collections import Counter
    totals = {}
    for method in (baseline, prepare):
        counts = Counter()
        for phase in ("warmup", "build"):
            for transition in ("negative", "expired", "new_vectors", "replacement", "broken", "stable"):
                result = scenario(method, transition, phase)
                outcome = result if method is baseline else (
                    "prepared" if result.reason == "prepared" else "deferred")
                expected = "prepared" if transition == "stable" else "deferred"
                counts["correct" if expected == outcome else outcome + "_unexpected"] += 1
        totals[method.__name__] = dict(counts)
    return totals


if __name__ == "__main__":
    print(json.dumps(benchmark(), sort_keys=True))
