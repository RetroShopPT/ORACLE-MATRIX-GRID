"""Isolated competency: signed low-byte displacement and 24-bit wrap.
This models the stated arithmetic exercise, not instruction fetch/prefetch or DBcc.
"""
import re
M=1<<24
_PATTERN=re.compile(r"PC after fetch=(\d+)\. Add signed 8-bit displacement encoded by low byte of (\d+)\. Wrap to 24 bits\.")
def steps(pc:int,encoded:int)->dict:
    if type(pc) is not int or type(encoded) is not int or not 0<=pc<1<<32 or not 0<=encoded<1<<32:
        raise ValueError("unsigned 32-bit operands required")
    byte=encoded&255
    signed=byte if byte<128 else byte-256
    return {"low_byte":byte,"signed_displacement":signed,"unwrapped":pc+signed,"result":(pc+signed)%M}
def prompt(pc,encoded):
    steps(pc,encoded)
    return f"M68K: PC after fetch={pc}. Add signed 8-bit displacement encoded by low byte of {encoded}. Wrap to 24 bits."
def key(q):
    text=q.split(": ",1)[-1] if re.match(r"^(M68K|ARM64|C|CPP|VERILOG|PYTHON|SWIFT|LOGIC): ",q) else q
    m=_PATTERN.fullmatch(text)
    if not m:return None
    pc,encoded=map(int,m.groups())
    if not 0<=pc<1<<32 or not 0<=encoded<1<<32:return None
    return (pc%M,encoded%256)
DIRECT="Solve the trace. Output only an unsigned decimal integer."
DECOMPOSED=("Use these steps: extract b = encoded mod 256; if b >= 128, displacement = b - 256, "
            "otherwise displacement = b. Add displacement to PC after fetch, then reduce modulo 16777216. "
            "Output only the final unsigned decimal integer.")
def example(pc,encoded):
    s=steps(pc,encoded)
    return {"question":prompt(pc,encoded),"steps":s,"answer":str(s["result"])}
