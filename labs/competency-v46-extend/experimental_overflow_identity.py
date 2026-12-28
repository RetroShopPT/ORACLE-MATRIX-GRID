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
    if (type(src) is not int or type(dst) is not int or
            not 0 <= src < mod or not 0 <= dst < mod):
        raise ValueError("invalid operand")
    if (type(x) is not int or type(z) is not int or
            x not in (0, 1) or z not in (0, 1)):
        raise ValueError("invalid prior flag")
    sign = mod >> 1
    if op == "ADDX":
        raw = dst + src + x
        carry = int(raw >= mod)
        overflow_mask = ~(src ^ dst)
    else:
        raw = dst - src - x
        carry = int(raw < 0)  # M68K C/X = borrow, not ARM64 no-borrow.
        overflow_mask = src ^ dst
    r = raw & (mod - 1)
    # Opposite input signs for subtraction, same signs for addition;
    # V is set exactly when that condition and the destination sign change
    # both hold. The low-width result already includes X.
    overflow = int(bool(overflow_mask & (dst ^ r) & sign))
    return r, (carry, int(bool(r & sign)), int(z and r == 0),
               overflow, carry)


def lookup_extended(query):
    """Strict synthetic intent; unknown or unavailable forms abstain."""
    if type(query) is not str or len(query) > 160 or not query.isascii():
        return None
    match = _PATTERN.fullmatch(" ".join(query.upper().split()))
    if match is None:
        return None
    op, size, a, b, x, z = match.groups()
    src = int(a, 16 if a.startswith("0X") else 10)
    dst = int(b, 16 if b.startswith("0X") else 10)
    width = _SIZES[size]
    try:
        r, flags = extended_ccr(op, width, src, dst, int(x), int(z))
    except ValueError:
        return None
    fx, fn, fz, fv, fc = flags
    return {"answer": f"{op}.{size} dst=0x{r:0{width//4}X} | "
                      f"X={fx} N={fn} Z={fz} V={fv} C={fc}",
            "route": "experimental_extended_ccr", "status": "verified_arithmetic",
            "complete": True, "generation_performed": False}


def experimental_route(query, legacy_lookup):
    """Only add a narrow verified route; preserve the supplied legacy fallback."""
    result = lookup_extended(query)
    return result if result is not None else legacy_lookup(query)
