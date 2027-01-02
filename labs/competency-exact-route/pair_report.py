"""Validate paired native/opt-in route checkpoint evidence (standard library).
No inference or production changes; partial comparisons are not full benchmarks.
"""
import math
import statistics

def _index(rows, expected):
    indexed={}
    for key,row in rows:
        if key not in expected or key in indexed:
            raise ValueError("unexpected_or_duplicate_pair")
        if not isinstance(row,dict):
            raise ValueError("invalid_row")
        if type(row.get("exact")) is not bool:
            raise ValueError("invalid_exact")
        ms=row.get("ms")
        if type(ms) not in (int,float) or not math.isfinite(ms) or ms<=0:
            raise ValueError("invalid_latency")
        if type(row.get("status")) is not int:
            raise ValueError("invalid_status")
        indexed[key]=row
    return indexed

def _stats(rows):
    a=sorted(r["ms"] for r in rows)
    return dict(n=len(a),exact=sum(r["exact"] for r in rows),
                p50_ms=round(statistics.median(a),3) if a else None,
                p95_ms=round(a[math.ceil(.95*len(a))-1],3) if a else None,
                length_finished=sum(r.get("finish")=="length" for r in rows))

def compare(expected,native,candidate):
    """Only matching successful native completions and opt-in responses count."""
    expected=tuple(expected)
    if not expected or len(set(expected))!=len(expected):
        raise ValueError("invalid_expected_pairs")
    a=_index(native,set(expected));b=_index(candidate,set(expected))
    if not set(b)<=set(a):
        raise ValueError("candidate_without_reference")
    matched=[];failed=[];missing=[]
    for k in expected:
        if k not in a:
            missing.append(k);continue
        row=a[k];route=row.get("native_router")
        if row["status"]!=200 or not isinstance(route,dict) or route.get("status")!="completed":
            failed.append(k);continue
        if k not in b:
            missing.append(k);continue
        if b[k]["status"]!=200 or b[k].get("finish")!="stop":
            failed.append(k);continue
        matched.append(k)
    x=_stats([a[k] for k in matched]);y=_stats([b[k] for k in matched])
    complete=len(matched)==len(expected)
    return dict(status="complete" if complete else "incomplete",expected=len(expected),
                missing=missing,failed=failed,native=x,candidate=y,
                gains=sum(b[k]["exact"] and not a[k]["exact"] for k in matched),
                regressions=sum(a[k]["exact"] and not b[k]["exact"] for k in matched),
                p50_ratio=round(x["p50_ms"]/y["p50_ms"],3) if complete and y["p50_ms"] else None)
