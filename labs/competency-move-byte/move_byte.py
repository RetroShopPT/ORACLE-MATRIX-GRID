"""Semantic reference, prompt variants and exact paired diagnostics; no training."""
import re
def solve(d,s,cc):
    if any(type(x) is not int for x in (d,s,cc)) or not(0<=d<=0xffffffff and 0<=s<=0xffffffff and 0<=cc<32):
        raise ValueError("invalid input")
    b=s&255
    return ((d&0xffffff00)|b,(cc&16)|(8 if b&128 else 0)|(4 if b==0 else 0))
def key(d,s,cc):
    # Exclude equivalent already-seen D0 result even when initial flags differ.
    return (d&0xffffff00,s&255)
DIRECT="Execute the Motorola MC68000 instruction. Return only D0=XXXXXXXX CCR=YY (uppercase hexadecimal, no 0x)."
DECOMPOSED=("Execute the Motorola MC68000 instruction. Compute source low byte (mask FF); "
            "preserve destination upper 24 bits, replace only its low byte. For CCR XNZVC, "
            "preserve X, N equals bit 7 of the moved byte, Z is set only for a zero byte, V and C clear. "
            "Return only D0=XXXXXXXX CCR=YY (uppercase hexadecimal, no 0x).")
def prompt(d,s,cc):
    solve(d,s,cc)
    return f"MC68000: MOVE.B D1,D0. D0=0x{d:08X}, D1=0x{s:08X}, CCR=0x{cc:02X}. Final D0 and CCR?"
def parse(text):
    if not isinstance(text,str):return None
    m=re.fullmatch(r"\s*D0\s*=\s*(?:0x)?([0-9a-f]{8})\s*[,;]?\s*CCR\s*=\s*(?:0x)?([0-9a-f]{2})\s*",text,re.I)
    if not m:return None
    return (int(m[1],16),int(m[2],16))
def diagnostic(rows,answers):
    if len(rows)!=len(answers):raise ValueError("length mismatch")
    result=dict(total=len(rows),full=0,d0=0,ccr=0,format_invalid=0,upper_preserved=0,low_byte=0,x=0,n=0,z=0,v=0,c=0)
    full=[]
    for row,text in zip(rows,answers):
        d,s,cc=row;want=solve(*row);got=parse(text)
        flags=got is not None
        if not flags:
            result["format_invalid"]+=1;full.append(False);continue
        dr,cr=got
        valid=0<=cr<32
        result["d0"]+=dr==want[0]
        result["ccr"]+=valid and cr==want[1]
        result["upper_preserved"]+=(dr&0xffffff00)==(d&0xffffff00)
        result["low_byte"]+=(dr&255)==(s&255)
        for mask,name in ((16,"x"),(8,"n"),(4,"z"),(2,"v"),(1,"c")):
            result[name]+=valid and (cr&mask)==(want[1]&mask)
        good=got==want;full.append(good);result["full"]+=good
    return result,full
