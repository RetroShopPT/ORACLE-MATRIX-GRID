"""Read-only cross-check between an independently pinned LSR plan and receipts."""
import json
from hashlib import sha256

from lsr_extension import extension
from lsr_pairs import digest, require
from lsr_receipts import _pin, _unique
from lsr_resume import plan


def _invalid_constant(_):
    raise ValueError("invalid JSON number")


def checked_extension(xs, spec, receipts, *, plan_bytes, plan_hash, batch, **pins):
    """The caller authenticates pins, source files, adapter and exclusion data.

    Only the spec and method fields affect this check. A synthetic score or a
    model_evaluated flag in the plan is never used as evaluation evidence.
    """
    _pin(plan_hash)
    require(type(plan_bytes) is bytes and 0 < len(plan_bytes) <= 65536)
    require(sha256(plan_bytes).hexdigest() == plan_hash)
    require(type(xs) in (tuple, list) and type(spec) is dict)
    inputs = tuple(xs)
    try:
        data = json.loads(plan_bytes.decode("utf-8-sig"), object_pairs_hook=_unique,
                          parse_constant=_invalid_constant)
        require(type(data) is dict and data["spec"] == spec)
        method = data["method"]
        require(type(method) is dict and set(method) == {
            "batch", "blocks", "rows", "file", "sources", "exclusions", "mode"})
        require(method["mode"] == "compare_models-nf4-LSR.W-1")
        require(type(method["batch"]) is int and type(batch) is int and method["batch"] == batch == 4)
        require(type(method["blocks"]) is int and method["blocks"] == 30)
        require(type(method["sources"]) is dict and method["sources"])
        for name, value in method["sources"].items():
            require(name.strip())
            _pin(value)
        _pin(method["file"])
        _pin(method["exclusions"])
        saved = data["spec"]
        require(type(saved["width"]) is int and type(spec["width"]) is int)
        expected = plan(inputs, ordered=saved["ordered"], report=saved["report"],
                        weights=saved["weights"], config=saved["config"],
                        revision=saved["revision"], method=digest(method), width=20)
        require(saved == expected)
        rows = [{"prompt": f"MC68000: LSR.W #1,D0 with D0={x}. New carry bit?",
                 "answer": str(x & 1)} for x in inputs]
        require(method["rows"] == digest(rows))
    except (TypeError, KeyError, RecursionError, OverflowError) as exc:
        raise ValueError("invalid LSR plan") from exc
    return extension(inputs, expected, receipts, plan_hash=plan_hash, batch=batch, **pins)
