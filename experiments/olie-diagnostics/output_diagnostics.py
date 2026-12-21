"""Aggregate-only output diagnostics. Never change the acceptance score."""
import re

CATEGORIES=("exact_correct","non_exact_correct","wrong_numeric",
            "empty","hex_format","other_format","non_text")

def diagnose(rows, outputs, score, parse_answer):
    if len(rows)!=len(outputs) or any(len(score[k])!=len(rows) for k in ("exact","semantic")):
        raise ValueError("output count")
    result=dict.fromkeys(CATEGORIES,0)
    for row,text,exact,semantic in zip(rows,outputs,score["exact"],score["semantic"]):
        if exact and semantic:
            kind="exact_correct"
        elif semantic:
            kind="non_exact_correct"
        elif not isinstance(text,str):
            kind="non_text"
        elif not text.strip():
            kind="empty"
        elif parse_answer(text) is not None:
            kind="wrong_numeric"
        elif re.fullmatch(r"0x[0-9a-f]{1,8}",text.strip(),re.I):
            kind="hex_format"
        else:
            kind="other_format"
        result[kind]+=1
    return result
