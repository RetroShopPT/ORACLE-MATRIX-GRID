"""Aggregate diagnostics for complete and incomplete SWAP outputs."""
import re


def classify(evidence, target, bits):
    if bits not in (16, 32) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", target):
        raise ValueError("invalid reference")
    if int(target) >= 1 << bits:
        raise ValueError("reference overflow")
    s = evidence["text"]
    if type(evidence["complete"]) is not bool or type(s) is not str:
        raise ValueError("invalid evidence")
    if not evidence["complete"]:
        return "incomplete"
    if not re.fullmatch(r"0|[1-9][0-9]*", s):
        return "format"
    if len(s) > 10 or int(s) >= 1 << bits:
        return "overflow"
    return "exact" if s == target else "wrong_number"

