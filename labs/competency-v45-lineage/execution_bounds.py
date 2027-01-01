"""What can paired totals prove about a subset? Read-only, no model calls."""


def bounds(score, size):
    """Inclusive extrema for change in correct answers, not percentage points.

    Requires exactly the same examples before and after. Regressions count
    previously correct answers that became wrong. Family membership is fixed.
    """
    required = ("total", "baseline", "candidate", "regressions")
    if type(score) is not dict or any(type(score.get(k)) is not int for k in required):
        raise ValueError("paired counts required")
    n, b, c, losses = (score[k] for k in required)
    gains = c - b + losses
    if type(size) is not int or not 0 <= size <= n or n <= 0:
        raise ValueError("invalid subset")
    if min(gains, losses, b - losses, n - b - gains) < 0:
        raise ValueError("infeasible transition counts")
    # Largest change uses +1 first, then 0, and -1 only if unavoidable.
    def maximum(up, down):
        return min(up, size) - max(0, size - (n - down))

    return -maximum(losses, gains), maximum(gains, losses)


def execution_delta(score, rows):
    """Input rows must be from a single split returned by verified_batch."""
    from v45_semantic_audit import keys

    if type(rows) not in (list, tuple) or not rows:
        raise ValueError("missing split")
    if any(type(r) is not dict or type(r.get("id")) is not str or not r["id"]
           or r.get("split") not in ("validation", "test") for r in rows):
        raise ValueError("invalid evaluation row")
    if len({r["id"] for r in rows}) != len(rows) or len({r["split"] for r in rows}) != 1:
        raise ValueError("mixed or repeated rows")
    if type(score) is not dict or score.get("total") != len(rows):
        raise ValueError("wrong denominator")
    size = sum(keys(r)[0] == "execute" for r in rows)
    lo, hi = bounds(score, size)
    if not size:
        raise ValueError("no execution rows")
    return dict(execution_rows=size, minimum=lo, maximum=hi, gain_required=lo > 0)
