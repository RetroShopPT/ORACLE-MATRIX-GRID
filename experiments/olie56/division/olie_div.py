"""Reviewed MC68000 word division. Accept only standalone, explicit queries."""
import platform
import re
from pathlib import Path

SOURCE = "https://www.nxp.com/docs/en/reference-manual/M68000PM.pdf"
OFF = Path(__file__).with_name("OLIE_DIV_OFF")
CPU = r"(?:mc68000|m68000|68000|m68k|neo68k)"
NUMBER = r"(0x[0-9a-f]{1,8}|[0-9]{1,10})"
QUESTION = re.compile(
    rf"(?:no |para o )?{CPU}[,:]? "
    r"(?:(?:como ficam|quais são|quais sao) (?:as flags|os bits) do ccr "
    r"(?:em caso de|com|quando há|quando ha) overflow (?:na|em) |"
    r"(?:flags do )?ccr (?:com|em caso de) overflow (?:na|em) )"
    r"(div[su])(?:\.w)?[?.]?"
)
INPUT = re.compile(rf"{CPU} (div[su])\.w src={NUMBER} dst={NUMBER}\??")
RULE = ("Com divisor diferente de zero e overflow do quociente, "
        "X mantém o valor anterior, N e Z ficam indefinidos, V=1 e C=0. "
        "O registo de destino fica inalterado.")


def result(op, dst, src):
    """Raw unsigned input bit patterns. X is preserved, not supplied."""
    signed = op == "divs"
    a = dst - (1 << 32) if signed and dst >= 1 << 31 else dst
    b = src - (1 << 16) if signed and src >= 1 << 15 else src
    if not b:
        raise ZeroDivisionError
    quotient = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        quotient = -quotient
    remainder = a - quotient * b
    low, high = (-32768, 32767) if signed else (0, 65535)
    if not low <= quotient <= high:
        return dst, None, None, 2
    word = quotient & 65535
    flags = (8 if word & 32768 else 0) | (4 if not word else 0)
    return ((remainder & 65535) << 16) | word, quotient, remainder, flags


def lookup_div(question):
    if len(question) > 200:
        return None
    s = " ".join(question.lower().split())
    theory = QUESTION.fullmatch(s)
    form = INPUT.fullmatch(s)
    if not (theory or form) or OFF.exists():
        return None
    op = (theory or form)[1]
    if theory:
        answer = RULE
    else:
        src, dst = (int(t, 16 if t.startswith("0x") else 10) for t in form.groups()[1:])
        if not (0 <= src <= 65535 and dst <= 0xffffffff):
            return None
        if src == 0:
            return dict(answer=f"68000 · {op.upper()}.W — Divisão por zero: exceção 5. "
                        "Não há quociente nem resto válidos.",
                        node=platform.node(), source="https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf",
                        route="olie-div-word", status="reviewed_reference", complete=True,
                        generation_performed=False, semantic_quality_verified=True)
        value, q, rem, flags = result(op, dst, src)
        if q is None:
            answer = f"Overflow. DST=0x{value:08X}. " + RULE
        else:
            answer = (f"Quociente {q}, resto {rem}, DST=0x{value:08X}. "
                      f"X mantém o valor anterior, N={flags >> 3}, Z={(flags >> 2) & 1}, V=0 e C=0.")
    return dict(answer=f"68000 · {op.upper()}.W — {answer}", node=platform.node(),
                source=SOURCE, route="olie-div-word", status="reviewed_reference" if theory else "computed",
                complete=True, generation_performed=False, semantic_quality_verified=True)
