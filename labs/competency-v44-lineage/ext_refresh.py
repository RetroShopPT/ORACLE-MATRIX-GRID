"""Audit a frozen v44 panel after a verified lineage extension. No model calls."""
import re
from lineage_panel import _key, digest, require

FAMILY = 'ext.w d0'
PATTERN = re.compile(r'MC68000: EXT\.W D0 with D0=(0|[1-9][0-9]{0,9})\. Low word unsigned\?')


def project(row, operand_key):
    key = _key(row, operand_key)
    if key[1] != FAMILY:
        return key
    match = PATTERN.fullmatch(row['prompt'])
    require(match is not None)
    x = int(match[1])
    require(x < 2**32 and type(key[-1]) is int)
    require(key == ('m68k', FAMILY, 'low word unsigned', x % 256))
    return key


def candidates(x):
    """Preserve upper 24 bits and sign. Prefer a single changed low bit."""
    require(type(x) is int and 0 <= x < 2**32)
    return (x ^ mask for mask in sorted(range(1, 128), key=int.bit_count))


def refresh(panel, batches, *, manifest, controls, operand_key, question, expected):
    """Verify all splits. Abort for other affected families or exhausted strata.

    The caller independently verifies the full chain, the manifest and earlier
    controls, then validates labels with an independent reference before use.
    """
    require(len(panel) == 100 and digest(panel) == expected)
    require(len(manifest) == len(batches) > 0 and len(set(manifest)) == len(manifest))
    keys = [project(r, operand_key) for r in panel]
    require(len(set(keys)) == 100 and sum(k[1] == FAMILY for k in keys) == 10)
    used = {project(r, operand_key) for r in controls}
    require(len(controls) == len(used) == 200 and used.isdisjoint(keys))
    hits = []
    for depth, (batch, fp) in enumerate(zip(batches, manifest)):
        require(digest(batch) == fp and set(batch) == {'train', 'validation', 'test'})
        for split, size in (('train', 80), ('validation', 10), ('test', 10)):
            rows = batch[split]
            require(len(rows) == size and all(r['split'] == split for r in rows))
            seen = {project(r, operand_key) for r in rows}
            hits.extend((depth, split, i) for i, k in enumerate(keys) if k in seen)
            used.update(seen)
    dirty = [i for i, k in enumerate(keys) if k in used]
    require(all(keys[i][1] == FAMILY for i in dirty))
    result = list(panel)
    occupied = used.union(keys)
    for i in dirty:
        x = int(PATTERN.fullmatch(panel[i]['prompt'])[1])
        for y in candidates(x):
            k = (*keys[i][:-1], y % 256)
            if k in occupied:
                continue
            row = question(4, y, 0)
            require(project(row, operand_key) == k)
            require(int(PATTERN.fullmatch(row['prompt'])[1]) == y)
            occupied.add(k)
            result[i] = row
            break
        else:
            raise ValueError('no independent EXT.W byte of the same sign')
    final = {project(r, operand_key) for r in result}
    require(len(final) == 100 and used.isdisjoint(final))
    return result, dict(overlap=hits, changed=dirty, retained=100-len(dirty),
                        before=expected, after=digest(result), remaining=0,
                        training=False, model_evaluated=False, admitted=False)
