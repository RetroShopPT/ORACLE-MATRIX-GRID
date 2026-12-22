"""Qualify paired shadow/native HTTP results; never count a deferred call as a model error."""
import math
import statistics

def _index(rows, expected):
    indexed = {}
    for row in rows:
        i = row["i"]
        if type(i) is not int or i not in expected or i in indexed:
            raise ValueError("unexpected or duplicate pair index")
        indexed[i] = row
    return indexed

def _valid(row):
    t = row.get("ms")
    return (row.get("status") == 200 and type(row.get("exact")) is bool
            and row.get("finish") in ("stop", "length")
            and type(t) in (int, float) and math.isfinite(t) and t >= 0)

def _stats(rows):
    if not rows:
        return dict(n=0, exact=0, stop=0, p50_ms=None, p95_ms=None)
    times = sorted(r["ms"] for r in rows)
    return dict(n=len(rows), exact=sum(r["exact"] for r in rows),
                stop=sum(r["finish"] == "stop" for r in rows),
                p50_ms=round(statistics.median(times), 3),
                p95_ms=round(times[math.ceil(.95 * len(times))-1], 3))

def qualify(indices, native_rows, candidate_rows):
    """Call only after validating frozen manifest and gateway hashes.
    Reject malformed or duplicate evidence; report only completed matched pairs.
    No model improvement or production latency claim follows from this report.
    """
    if any(type(i) is not int or i < 0 for i in indices) or len(set(indices)) != len(indices):
        raise ValueError("invalid frozen indices")
    expected = set(indices)
    native = _index(native_rows, expected)
    candidate = _index(candidate_rows, expected)
    matched, incomplete, unpaired = [], [], []
    for i in indices:
        n, c = native.get(i), candidate.get(i)
        if n is None and c is None:
            unpaired.append(i)
            continue
        if n is None or c is None or not _valid(n) or not _valid(c):
            incomplete.append(i)
            continue
        nr = n.get("native_router")
        if not isinstance(nr, dict) or nr.get("status") != "completed" or not nr.get("model"):
            incomplete.append(i)
            continue
        matched.append(i)
    b = _stats([native[i] for i in matched])
    t = _stats([candidate[i] for i in matched])
    return dict(matched=matched, incomplete=incomplete, unattempted=unpaired,
                complete=len(matched)==len(indices) and bool(indices),
                baseline=b, candidate=t, models=sorted({native[i]["native_router"]["model"] for i in matched}),
                p50_ratio=round(b["p50_ms"]/t["p50_ms"], 3) if matched and t["p50_ms"] else None)
