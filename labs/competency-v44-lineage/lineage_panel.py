"""Offline v44 panel audit. Call only after verifying every batch and chain link."""
from collections import Counter
import hashlib
import json


def digest(rows):
    raw = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def require(ok):
    if not ok:
        raise ValueError("invalid or insufficient v44 panel evidence")


def _key(row, operand_key):
    key = operand_key(row)
    require(isinstance(key, tuple) and len(key) >= 3 and key[0] == "m68k")
    require(type(key[1]) is str and bool(key[1]))
    return key


def repair(panel, batches, *, manifest, controls, reserve, operand_key, expected):
    """Supply verified batches head first, two earlier panels and a reserve.

    Retain clean rows in place. Never use an answer, score or model to select
    a replacement. Keys are per question family from the pinned projection.
    The manifest must come independently from the verified lineage.
    """
    require(len(panel) == 100 and digest(panel) == expected)
    require(len(batches) == len(manifest) > 0 and len(set(manifest)) == len(manifest))
    require(len(controls) == 200 and len(reserve) == 100)
    keys = [_key(r, operand_key) for r in panel]
    families = [k[1] for k in keys]
    require(len(set(keys)) == 100 and len(set(families)) == 10)
    require(all(families[i] == families[i // 10 * 10] for i in range(100)))
    used = {_key(r, operand_key) for r in controls}
    require(len(used) == 200 and used.isdisjoint(keys))
    hits = []
    for batch, fingerprint in zip(batches, manifest):
        require(digest(batch) == fingerprint and set(batch) == {"train", "validation", "test"})
        counts = {}
        for split, size in (("train", 80), ("validation", 10), ("test", 10)):
            rows = batch[split]
            require(len(rows) == size and all(r["split"] == split for r in rows))
            blocked = {_key(r, operand_key) for r in rows}
            counts[split] = len(blocked.intersection(keys))
            used.update(blocked)
        hits.append(counts)
    dirty = [i for i, key in enumerate(keys) if key in used]
    available = []
    seen = used.union(keys)
    for row in reserve:
        key = _key(row, operand_key)
        if key not in seen:
            available.append((key[1], row))
            seen.add(key)
    result = list(panel)
    for i in dirty:
        pos = next((p for p, (family, _) in enumerate(available)
                    if family == families[i]), None)
        require(pos is not None)
        result[i] = available.pop(pos)[1]
    final = [_key(r, operand_key) for r in result]
    require(len(set(final)) == 100 and used.isdisjoint(final))
    require([k[1] for k in final] == families)
    return result, dict(hits=hits, replaced=dirty, retained=100-len(dirty),
                        affected=dict(Counter(families[i] for i in dirty)),
                        before=expected, after=digest(result), remaining=0,
                        training=False, model_evaluated=False, admitted=False)
