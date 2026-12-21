"""Experimental, pure advice only. No dispatch, loading, promotion or gate changes.

Inputs must come from trusted benchmark and scheduler observations. A recommendation
is not a lease; the caller must revalidate ownership and resources before execution.
"""
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class Evidence:
    model: str
    revision: str
    node: str
    scope: str
    suite_sha: str
    route: str
    total: int
    correct: int
    complete: int
    p50_ms: float
    p95_ms: float
    peak_ram_mib: int
    peak_vram_mib: int
    independent: bool

@dataclass(frozen=True)
class Capacity:
    node: str
    fresh: bool
    lease: bool
    paused: bool
    idle: bool
    thermal_ok: bool
    mains: bool
    ram_margin_mib: int
    vram_margin_mib: int

def nonnegative(x):
    return type(x) in (float, int) and isfinite(x) and x >= 0

def count(x):
    return type(x) is int and x >= 0

def digest(x):
    return isinstance(x, str) and len(x) == 64 and all(c in '0123456789abcdef' for c in x)

def eligible(e, c, *, scope, suite_sha, route, min_correct, min_total, interactive):
    if not (e.scope == scope and digest(suite_sha) and e.suite_sha == suite_sha
            and e.route == route and e.independent is True and e.model and e.revision):
        return False
    if not (count(e.total) and count(e.correct) and count(e.complete)
            and e.total >= min_total and e.total > 0
            and e.complete == e.total and e.correct <= e.complete
            and e.correct / e.total >= min_correct):
        return False
    if not (nonnegative(e.p50_ms) and nonnegative(e.p95_ms) and e.p95_ms >= e.p50_ms
            and count(e.peak_ram_mib) and count(e.peak_vram_mib)):
        return False
    if c is None or c.node != e.node or c.node not in ('windows-01','linux-01','mac'):
        return False
    if not (c.fresh is True and c.lease is True and c.paused is False
            and c.thermal_ok is True and (c.node != 'mac' or c.mains is True)):
        return False
    if interactive:
        # Windows remains the sole production interactive coordinator.
        if c.node != 'windows-01':
            return False
    elif c.idle is not True:
        return False
    return (count(c.ram_margin_mib) and count(c.vram_margin_mib)
            and c.ram_margin_mib >= e.peak_ram_mib
            and c.vram_margin_mib >= e.peak_vram_mib)

def recommend(evidence, capacities, *, scope, suite_sha, route,
              min_correct, min_total, interactive=False, exact_tool_verified=False):
    """Return a recommendation; verified exact result means request-specific proof.

    Thresholds are caller-owned, never inferred from candidate scores. Unknown
    measurements are ineligible; caller must preserve stable routing on deferral.
    The tool branch recommends a result already obtained, never runs a tool.
    """
    if not (nonnegative(min_correct) and min_correct <= 1
            and count(min_total) and min_total > 0 and type(interactive) is bool):
        raise ValueError('invalid evaluation policy')
    if exact_tool_verified is True:
        return 'verified_tool', None
    qualifying = [e for e in evidence if eligible(
        e, capacities.get(e.node), scope=scope, suite_sha=suite_sha, route=route,
        min_correct=min_correct, min_total=min_total, interactive=interactive)]
    if not qualifying:
        return 'defer', None
    # Rank accuracy before tail latency; TTFT alone is not adequate.
    best = min(qualifying, key=lambda e: (-e.correct/e.total, e.p95_ms, e.p50_ms,
                                        e.peak_ram_mib+e.peak_vram_mib,
                                        e.node,e.model,e.revision))
    return 'recommend', best
