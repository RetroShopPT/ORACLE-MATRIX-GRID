"""Offline lower bound on both-correct LSR pairs, for completed runs only."""
from lsr_pairs import carry, require
from lsr_receipts import verify
import json


def _minimum(order, width, counts):
    """Minimum given a single series of block counts, ignoring other series."""
    n = len(order)
    require(0 < n <= 600 and type(width) is int and width > 0)
    require(n == width * len(counts))
    require(all(type(k) is int and 0 <= k <= width for k in counts))
    for x in order:
        carry(x)
    members = set(order)
    require(len(members) == n and all(x ^ 1 in members for x in order))
    require(len({x & 65535 for x in order}) == n)

    # One left vertex per correct answer slot, one right vertex per pair.
    # Treat a pair contained entirely in one block as a single neighbour.
    edges = []
    for i, count in enumerate(counts):
        pairs = sorted({x >> 1 for x in order[i*width:(i+1)*width]})
        edges.extend([pairs] * count)
    owners = {}

    def augment(slot, seen):
        for pair in edges[slot]:
            if pair in seen:
                continue
            seen.add(pair)
            if pair not in owners or augment(owners[pair], seen):
                owners[pair] = slot
                return True
        return False

    for slot in range(len(edges)):
        augment(slot, set())
    return sum(counts) - len(owners)


def paired_floor(xs, spec, receipts, *, pins, anchor, plan_hash, batch):
    """Validate immutable byte snapshots before extracting any block counts."""
    order, data = tuple(xs), tuple(receipts)
    state = verify(order, spec, data, pins=tuple(pins), anchor=anchor,
                   plan_hash=plan_hash, batch=batch)
    if state["score"] is None:
        return None
    scores = [json.loads(b.decode("utf-8-sig"))["record"]["score"] for b in data]
    return {field: _minimum(order, spec["width"], [row[field] for row in scores])
            for field in ("baseline", "candidate", "exact_before", "exact_after")}
