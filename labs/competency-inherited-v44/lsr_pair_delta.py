"""Conservative interval for the change in fully correct LSR pairs."""
from collections import deque
import json

from lsr_pair_floor import _minimum
from lsr_pairs import require
from lsr_receipts import verify
from lsr_resume import counts


def _ceiling(order, width, hits):
    """Upper bound by directed flow, on inputs checked by _minimum.

    Each complete pair can send one unit each way between its two blocks.
    Each block thus sends and receives at most its number of correct rows.
    A pair inside a block contributes two units on the same arc. Dropping
    reciprocity is a relaxation, so round half the maximum flow down.
    """
    n = len(hits)
    source, sink = n, 2 * n + 1
    residual = [{} for _ in range(sink + 1)]

    def edge(a, b, capacity):
        residual[a][b] = residual[a].get(b, 0) + capacity
        residual[b][a] = 0

    for i, count in enumerate(hits):
        edge(source, i, count)
        edge(n + 1 + i, sink, count)
    owner = {x: i // width for i, x in enumerate(order)}
    for x, i in owner.items():
        edge(i, n + 1 + owner[x ^ 1], 1)

    flow = 0
    while True:
        parent = {source: None}
        todo = deque([source])
        while todo and sink not in parent:
            a = todo.popleft()
            for b, capacity in residual[a].items():
                if capacity and b not in parent:
                    parent[b] = a
                    todo.append(b)
        if sink not in parent:
            return flow // 2
        path = []
        b = sink
        while b != source:
            a = parent[b]
            path.append((a, b))
            b = a
        amount = min(residual[a][b] for a, b in path)
        for a, b in path:
            residual[a][b] -= amount
            residual[b][a] += amount
        flow += amount


def _interval(order, width, scores):
    """Only total correctness. Gains/regressions do not describe exact format."""
    for row in scores:
        counts(row, width)
    series = {key: [row[key] for row in scores]
              for key in ("baseline", "candidate", "gains", "regressions")}
    floor = {k: _minimum(order, width, v) for k, v in series.items()}
    upper = {k: _ceiling(order, width, series[k]) for k in ("baseline", "candidate")}
    # A gained pair needs a gained row. Two gains on one pair count only once.
    def changed(key):
        return sum(series[key]) - floor[key]

    low = max(floor["candidate"] - upper["baseline"], -changed("regressions"))
    high = min(upper["candidate"] - floor["baseline"], changed("gains"))
    require(low <= high)
    return low, high


def paired_delta(xs, spec, receipts, *, pins, anchor, plan_hash, batch):
    """Return None until all 600 rows are verified. No per-row reconstruction."""
    order, data = tuple(xs), tuple(receipts)
    state = verify(order, spec, data, pins=tuple(pins), anchor=anchor,
                   plan_hash=plan_hash, batch=batch)
    if state["score"] is None:
        return None
    scores = [json.loads(b.decode("utf-8-sig"))["record"]["score"] for b in data]
    return _interval(order, spec["width"], scores)
