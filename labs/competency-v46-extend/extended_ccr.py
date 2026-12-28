"""Experimental, pure M68000 ADDX/SUBX register-width arithmetic.
No model inference, training, I/O, memory addressing or production routing.
"""
import re

_SIZES = {"B": 8, "W": 16, "L": 32}
_PATTERN = re.compile(
    r"(?:M68K|NEO68K|68000) (ADDX|SUBX)\.([BWL]) "
    r"SRC=(0X[0-9A-F]{1,8}|[0-9]{1,10}) "
    r"DST=(0X[0-9A-F]{1,8}|[0-9]{1,10}) X=([01]) Z=([01])\??",
    re.ASCII,
)


def extended_ccr(op, width, src, dst, x, z):
    """Return (low-width result, X,N,Z,V,C tuple), rejecting invalid state."""
    if op not in ("ADDX", "SUBX") or type(width) is not int or width not in (8, 16, 32):
        raise ValueError("unsupported operation or width")
    mod = 1 << width
    if any(type(v) is not int or not 0 <= v < mod for v in (src, dst)):
        raise ValueError("invalid operand")
    if any(type(v) is not int or v not in (0, 1) for v in (x, z)):
        raise ValueError("invalid prior flag")
    sign = mod >> 1
    signed_src = src - mod if src & sign else src
    signed_dst = dst - mod if dst & sign else dst
    if op == "ADDX":
        raw = dst + src + x
        signed_raw = signed_dst + signed_src + x
        carry = int(raw >= mod)
    else:
        raw = dst - src - x
        signed_raw = signed_dst - signed_src - x
        carry = int(raw < 0)  # M68K C/X = borrow, not ARM64 no-borrow.
    r = raw & (mod - 1)
    return r, (carry, int(bool(r & sign)), int(z and r == 0),
               int(not -sign <= signed_raw < sign), carry)


def lookup_extended(query):
    """Strict synthetic intent; unknown or unavailable forms abstain."""
    if type(query) is not str or len(query) > 160 or not query.isascii():
        return None
    match = _PATTERN.fullmatch(" ".join(query.upper().split()))
    if match is None:
        return None
    op, size, a, b, x, z = match.groups()
    src, dst = (int(s, 16 if s.startswith("0X") else 10) for s in (a, b))
    width = _SIZES[size]
    try:
        r, flags = extended_ccr(op, width, src, dst, int(x), int(z))
    except ValueError:
        return None
    return {"answer": f"{op}.{size} dst=0x{r:0{width//4}X} | " +
            " ".join(f"{f}={v}" for f, v in zip("XNZVC", flags)),
            "route": "experimental_extended_ccr", "status": "verified_arithmetic",
            "complete": True, "generation_performed": False}


def experimental_route(query, legacy_lookup):
    """Only add a narrow verified route; preserve the supplied legacy fallback."""
    result = lookup_extended(query)
    return result if result is not None else legacy_lookup(query)
