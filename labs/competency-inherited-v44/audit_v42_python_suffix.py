"""Partial Python v42 ancestry audit. No evaluation admission or model calls.

Exact prompt overlap covers all known rows. Semantic projection covers only the
public v42 ring-capacity question grammar and positive bounded operands.
"""
import json
import re

from audit_v42_c_suffix import _audit

UINT32_MAX = 2**32-1
NUMBER = r"(0|[1-9][0-9]{0,9})"
RING = re.compile(
    r"PYTHON: Ring capacity "+NUMBER+r", one empty slot\. Read index="+NUMBER+
    r" modulo capacity, write index="+NUMBER+r" modulo capacity\. Free slots\?",
    re.ASCII)


def ring_key(prompt):
    """Return input equivalence, not answer equivalence; reject unknown forms."""
    if type(prompt) is not str or len(prompt) > 160:
        return None
    match = RING.fullmatch(prompt)
    if match is None:
        return None
    cap, read, write = map(int, match.groups())
    if not (2 <= cap <= UINT32_MAX and read <= UINT32_MAX and write <= UINT32_MAX):
        return None
    return cap, read % cap, write % cap


def overlap(source, target):
    exact = {r["prompt"] for r in source}
    projected = {k for r in source if (k := ring_key(r["prompt"])) is not None}
    target_native = [k for r in target if (k := ring_key(r["prompt"])) is not None]
    return dict(source_rows=len(source), target_rows=len(target),
                exact_hits=sum(r["prompt"] in exact for r in target),
                native_source_recognized=sum(ring_key(r["prompt"]) is not None for r in source),
                native_target_recognized=len(target_native),
                native_projected_hits=sum(k in projected for k in target_native),
                semantic_unqualified_target_rows=len(target)-len(target_native))


def audit(runs, bank, candidate, expected, revision, limit=32):
    report = _audit(runs, bank, candidate, expected, revision, limit,
                    domain="python", compare=overlap,
                    projection_scope="PYTHON v42 ring capacity, reserved slot, u32 operands only")
    report["semantic_independence_verified"] = False
    return report


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", type=Path)
    p.add_argument("bank", type=Path)
    p.add_argument("candidate")
    p.add_argument("sha256")
    p.add_argument("revision")
    a=p.parse_args()
    print(json.dumps(audit(a.runs,a.bank,a.candidate,a.sha256,a.revision),sort_keys=True))
