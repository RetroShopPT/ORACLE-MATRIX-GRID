"""Two short model requests plus typed composition; no repair of model predictions."""
import re
BYTE="Return only two hexadecimal digits (no 0x)."
CCR="MC68000 MOVE.B flags XNZVC: preserve X, N=bit 7, Z=low byte zero, V=C=0. Return only two hexadecimal digits."
def byte_prompt(d,s,cc):
    return f"Low byte of 0x{s:08X}?"
def ccr_prompt(d,s,cc):
    return f"MOVE.B D1,D0: D1=0x{s:08X}, initial CCR=0x{cc:02X}. Final CCR?"
def parse(text,maximum):
    if not isinstance(text,str) or not re.fullmatch(r"\s*(?:0x)?[0-9a-f]{2}\s*",text,re.I):return None
    n=int(text.strip(),16)
    return n if n<=maximum else None
def compose(d,byte,ccr):
    if type(d) is not int or not 0<=d<=0xffffffff:raise ValueError("invalid D0")
    if type(byte) is not int or not 0<=byte<=255 or type(ccr) is not int or not 0<=ccr<32:return None
    return (d&0xffffff00)|byte,ccr
def assess(rows,byte_answers,ccr_answers,expected):
    if not len(rows)==len(byte_answers)==len(ccr_answers)==len(expected):raise ValueError("length mismatch")
    stats=dict(total=len(rows),byte_parsed=0,ccr_parsed=0,byte_correct=0,ccr_correct=0,full=0,format_invalid=0,numeric_error=0,upper_preserved=0)
    flags=[]
    for (d,s,cc),a,b,want in zip(rows,byte_answers,ccr_answers,expected):
        low=parse(a,255);cr=parse(b,31);got=compose(d,low,cr)
        stats["byte_parsed"]+=low is not None
        stats["ccr_parsed"]+=cr is not None
        stats["byte_correct"]+=low==(want[0]&255)
        stats["ccr_correct"]+=cr==want[1]
        stats["format_invalid"]+=got is None
        good=got==tuple(want);flags.append(good);stats["full"]+=good
        stats["numeric_error"]+=got is not None and not good
        stats["upper_preserved"]+=got is not None and got[0]&0xffffff00==d&0xffffff00
    return stats,flags
