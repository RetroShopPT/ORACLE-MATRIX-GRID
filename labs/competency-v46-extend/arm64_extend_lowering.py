"""Experimental register-width ADDX/SUBX -> AArch64 ADCS/SBCS lowering.

The executable model below is not an ARM processor or a production router.
The intermediate is a single 32-bit flag-setting instruction, plus packing,
carry conversion, result extraction and sticky-Z reconstruction.
"""
from extended_ccr import _PATTERN, _SIZES

_MASK32 = 0xffffffff
_SIGN32 = 0x80000000

def lower(op, width, src, dst, x, z):
    """Return (instruction, shifted_src, shifted_dst, arm_c, shift, old_z)."""
    if op not in ("ADDX", "SUBX") or type(width) is not int or width not in (8, 16, 32):
        raise ValueError("unsupported operation or width")
    mod = 1 << width
    if (type(src) is not int or type(dst) is not int or
            not 0 <= src < mod or not 0 <= dst < mod):
        raise ValueError("invalid operand")
    if (type(x) is not int or type(z) is not int or
            x not in (0, 1) or z not in (0, 1)):
        raise ValueError("invalid prior flag")
    shift = 32 - width
    # For ADDX, all-one padding in one operand propagates Cin=X into
    # the significant field. For SUBX, zero padding propagates borrow X.
    # ARM SBCS consumes 1-C and outputs C=no-borrow, unlike M68K SUBX.
    if op == "ADDX":
        return ("ADCS", src << shift, (dst << shift) | ((1 << shift)-1),
                x, shift, z)
    return ("SBCS", src << shift, dst << shift, 1-x, shift, z)

def arm32_model(instruction, src, dst, c):
    """Model the result and NZCV of the generated 32-bit instruction."""
    a = src - (1 << 32) if src & _SIGN32 else src
    b = dst - (1 << 32) if dst & _SIGN32 else dst
    if instruction == "ADCS":
        raw = dst + src + c
        signed = b + a + c
        carry = int(raw > _MASK32)
    elif instruction == "SBCS":
        raw = dst - src - (1-c)
        signed = b - a - (1-c)
        carry = int(raw >= 0)
    else:
        raise ValueError("unsupported instruction")
    result = raw & _MASK32
    return result, (int(bool(result & _SIGN32)), int(result == 0),
                    carry, int(not -_SIGN32 <= signed < _SIGN32))

def extended_ccr(op, width, src, dst, x, z):
    instruction, a, b, cin, shift, old_z = lower(op, width, src, dst, x, z)
    raw, (n, _arm_z, c, v) = arm32_model(instruction, a, b, cin)
    result = raw >> shift
    m68k_c = c if instruction == "ADCS" else 1-c
    # ARM Z is not M68K sticky Z and also sees the padding bits.
    return result, (m68k_c, n, int(old_z and result == 0), v, m68k_c)

def lookup_extended(query):
    """Same exact request/response contract as the pinned direct route."""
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
    result = lookup_extended(query)
    return result if result is not None else legacy_lookup(query)

def merge_data_register(old, low, width):
    """M68000 byte/word writes leave upper Dn bits untouched."""
    if (type(width) is not int or width not in (8, 16, 32) or
        type(old) is not int or not 0 <= old <= _MASK32 or
        type(low) is not int or not 0 <= low < (1 << width)):
        raise ValueError("invalid register write")
    mask = (1 << width)-1
    return (old & ~mask) | low
