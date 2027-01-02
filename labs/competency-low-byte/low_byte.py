"""Isolated unsigned low-byte competency; no CPU instruction side effects."""
import re
SYSTEM="Return only the unsigned decimal integer from 0 to 255. No explanation."
PREFIX="What is the unsigned low byte (least significant 8 bits) of "
PATTERN=re.compile(re.escape(PREFIX)+r"(0x[0-9A-F]{8}|0|[1-9][0-9]{0,9})\?",re.ASCII)
RESPONSE=re.compile(r"0|[1-9][0-9]{0,2}",re.ASCII)

def prompt(word,representation):
    if type(word) is not int or not 0<=word<2**32:raise ValueError("uint32 required")
    if representation=="decimal":text=str(word)
    elif representation=="hex":text=f"0x{word:08X}"
    else:raise ValueError("unknown representation")
    return PREFIX+text+"?"

def tool(question):
    m=PATTERN.fullmatch(question)
    if not m:raise ValueError("unsupported question")
    token=m.group(1)
    word=int(token,16 if token.startswith("0x") else 10)
    if not 0<=word<2**32:raise ValueError("uint32 required")
    return word&255

def parse(response):
    if not isinstance(response,str) or len(response)>64:return None
    s=response.strip(" \r\n\t")
    if not RESPONSE.fullmatch(s):return None
    v=int(s)
    return v if v<=255 else None

def compare(words,decimal,hexadecimal):
    if len(set(words))!=len(words) or len(words)!=len(decimal) or len(words)!=len(hexadecimal):
        raise ValueError("unaligned or repeated inputs")
    want=[tool(prompt(w,"decimal")) for w in words]
    assert want==[tool(prompt(w,"hex")) for w in words]
    a=[parse(r) for r in decimal];b=[parse(r) for r in hexadecimal]
    aa=[x==y for x,y in zip(a,want)];bb=[x==y for x,y in zip(b,want)]
    return dict(total=len(words),decimal_correct=sum(aa),hex_correct=sum(bb),
        decimal_format_ok=sum(v is not None for v in a),hex_format_ok=sum(v is not None for v in b),
        gains=sum(not x and y for x,y in zip(aa,bb)),regressions=sum(x and not y for x,y in zip(aa,bb)),
        both_correct=sum(x and y for x,y in zip(aa,bb)),both_wrong=sum(not x and not y for x,y in zip(aa,bb)))
