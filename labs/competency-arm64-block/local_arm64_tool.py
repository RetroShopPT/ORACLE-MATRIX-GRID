"""Experimental, bounded local-first tool; no worker, network, or routing changes.

Caller must hold the existing authorized lease and provide its live admission
check. A structured call is not a natural-language prompt or model answer.
"""
import json

from block import solve

TOOL = "arm64.add_eor_u32"
MAX_BYTES = 16_384
MAX_CASES = 256
MASK = 0xffffffff


class InvalidRequest(ValueError):
    """Invalid or unsupported request, without echoing input."""


class Deferred(RuntimeError):
    """Caller admission unavailable or denied."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidRequest("duplicate JSON field")
        result[key] = value
    return result


def _invalid_number(_):
    raise InvalidRequest("expected bounded unsigned integer")


def _integer(raw):
    if len(raw) > 10 or raw.startswith("-"):
        raise InvalidRequest("expected bounded unsigned integer")
    value = int(raw)
    if value > MASK:
        raise InvalidRequest("expected bounded unsigned integer")
    return value


def decode(raw):
    """Bound allocation and validate complete request before admission."""
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
        raise InvalidRequest("invalid request size or type")
    try:
        request = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                             parse_int=_integer, parse_float=_invalid_number,
                             parse_constant=_invalid_number)
    except (ValueError, RecursionError):
        raise InvalidRequest("invalid bounded JSON request") from None
    if (type(request) is not dict or set(request) != {"tool", "args"}
            or type(request["tool"]) is not str or request["tool"] != TOOL
            or type(request["args"]) is not dict
            or set(request["args"]) != {"cases"}):
        raise InvalidRequest("unsupported tool or schema")
    rows = request["args"]["cases"]
    if type(rows) is not list or not 1 <= len(rows) <= MAX_CASES:
        raise InvalidRequest("invalid batch size")
    for row in rows:
        if (type(row) is not list or len(row) != 2 or
                any(type(v) is not int or not 0 <= v <= MASK for v in row)):
            raise InvalidRequest("invalid operand pair")
    return rows


def _gate(allowed):
    try:
        permitted = callable(allowed) and allowed() is True
    except Exception:
        permitted = False
    if not permitted:
        raise Deferred("tool admission unavailable")


def _result(values):
    return {"tool": TOOL, "source": "deterministic", "results": values}


def dispatch(raw, allowed):
    """Execute only this allowlisted operation, atomically return a bounded batch.

    Validate all inputs before calling the gate; check again before returning.
    No callbacks take arguments from the request; no arbitrary command/path.
    The tool performs no model calls and does not claim model learning.
    """
    rows = decode(raw)
    _gate(allowed)
    values = [solve(x, y)[1] for x, y in rows]
    _gate(allowed)
    return _result(values)
