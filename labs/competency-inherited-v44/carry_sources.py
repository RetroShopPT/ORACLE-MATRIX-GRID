"""Diagnostic union of projected ADD.B carry sources, with no admission API."""
from itertools import chain

from carry_quota import capacity
from commutative_carry_overlap import FAMILY, canonical

EXTERNAL = ("practice", "earlier", "regression", "generated", "legacy")


def audit_sources(lineage, additional_sources):
    """Use reviewed projection keys, including None for every unknown row.

    Require each external category explicitly. Empty sequences denote an
    observed empty category, not missing data. Input completeness and origin
    must be established separately. No IDs, prompts or keys leave the report.
    """
    if type(additional_sources) is not dict or set(additional_sources) != set(EXTERNAL):
        raise ValueError("expected all external source categories")
    if any(type(rows) not in (list, tuple) for rows in additional_sources.values()):
        raise ValueError("expected materialized projections")

    # One bit per origin in the triangular byte-pair space. Replaying a row
    # or reversing its operands never increases distinct coverage twice.
    masks = bytearray(256 * 257 // 2)
    counts = {}

    def record(name, rows, bit):
        own = counts[name] = dict(rows=0, unknown=0, carry_rows=0,
                                  distinct=0, also_in_lineage=0)
        for key in rows:
            own["rows"] += 1
            if key is None:
                own["unknown"] += 1
            else:
                if type(key) is not tuple or len(key) < 2:
                    raise ValueError("invalid projection shape")
                norm = canonical(key)
                if norm[:2] == FAMILY:
                    own["carry_rows"] += 1
                    a, b = norm[2:]
                    pos = b * (b + 1) // 2 + a
                    if not masks[pos] & bit:
                        own["distinct"] += 1
                        if masks[pos] & 1:
                            own["also_in_lineage"] += 1
                        masks[pos] |= bit
            # Keep original orientation for the ordered diagnostic.
            yield key

    streams = [record("lineage", lineage, 1)]
    streams.extend(record(name, additional_sources[name], 1 << i)
                   for i, name in enumerate(EXTERNAL, 1))
    union = capacity(chain.from_iterable(streams))
    return dict(by_source=counts, union=union,
                external_only=union["canonical_distinct"] - counts["lineage"]["distinct"],
                all_projections_known=union["unknown"] == 0,
                provenance_verified=False, evaluation_admitted=False,
                model_evaluated=False, training=False, promoted=False)
