"""Bounded conservative low-word ADD operand overlap screen (evaluation only).

No file discovery, model, training, corpus writes, score or gate changes.
Caller supplies authorized parsed records, provenance, source coverage and
stable snapshots. Zero observed overlap is NOT a clearance or proof about
unseen data, pretraining, computed operands or all semantic equivalences.
"""
from collections import defaultdict
import re
import unicodedata

# ASCII numeric words only; reject partial matches in identifiers.
NUM = re.compile(r"(?<![\w])([+-]?(?:0[xX][0-9A-Fa-f]+|\$[0-9A-Fa-f]+|0[bB][01]+|%[01]+|[0-9A-Fa-f]+))(?![\w])")
MASK = 65535
MAX_NODES = 1024
MAX_CHARS = 32768
MAX_WORDS = 256

class ScreenLimit(ValueError):
    """Stop instead of silently passing an unscanned row."""

def key(a,b):
    if any(type(x) is not int or not 0 <= x <= 0xffffffff for x in (a,b)):
        raise ValueError("invalid candidate operands")
    return tuple(sorted((a & MASK,b & MASK)))

def normalized(s):
    if type(s) is not str or len(s)>MAX_CHARS:
        raise ScreenLimit("invalid prompt")
    return " ".join(unicodedata.normalize("NFKC",s).casefold().split())

def number_words(s):
    if len(s)>MAX_CHARS:raise ScreenLimit("text budget")
    s=unicodedata.normalize("NFKC",s)
    for m in NUM.finditer(s):
        raw=m.group(1); sign=-1 if raw.startswith("-") else 1
        word=raw.lstrip("+-")
        if len(word)>18:raise ScreenLimit("numeric word budget")
        if word.lower().startswith("0x"): values=(int(word[2:],16),)
        elif word.startswith("$"):values=(int(word[1:],16),)
        elif word.lower().startswith("0b"):values=(int(word[2:],2),)
        elif word.startswith("%"):values=(int(word[1:],2),)
        elif word.isascii() and word.isdecimal():
            # Unprefixed digit strings are ambiguous in assembly dumps.
            values=(int(word,10),int(word,16))
        elif any(c.isdigit() for c in word):values=(int(word,16),)
        else:
            # Pure A-F words can be hex literals OR assembly mnemonics.
            # Retain short alternatives conservatively, not an instruction parser.
            if len(word)>8:continue
            values=(int(word,16),)
        yield frozenset((sign*v)&MASK for v in values)

def record_words(row):
    """All scalar values in one row, preserving distinct numeric occurrences.

    Do not combine operands across different rows. IDs/answers can cause
    false positives; deliberately conservative. Unrecognized types fail.
    """
    stack=[row];nodes=chars=0;out=[]
    while stack:
        x=stack.pop();nodes+=1
        if nodes>MAX_NODES:raise ScreenLimit("node budget")
        if type(x) is dict:
            stack.extend(x.values())
        elif type(x) in (list,tuple):
            stack.extend(x)
        elif type(x) is str:
            chars+=len(x)
            if chars>MAX_CHARS:raise ScreenLimit("record text budget")
            out.extend(number_words(x))
        elif type(x) is int:
            if x.bit_length()>64:raise ScreenLimit("integer budget")
            out.append(frozenset((x&MASK,)))
        elif type(x) in (bool,type(None),float):
            # floats may encode numeric operands, hence refuse rather than
            # silently claiming all representations were checked.
            if type(x) is float:raise ScreenLimit("floating field unsupported")
        else:raise ScreenLimit("unsupported field")
        if len(out)>MAX_WORDS:raise ScreenLimit("numeric occurrence budget")
    return out

class Screen:
    """Compare normalized prompt baseline and conservative pair screen."""
    def __init__(self,candidates):
        if not 1<=len(candidates)<=512:raise ValueError("candidate count")
        self.prompts={};self.pairs={};self.adj=defaultdict(set)
        self.exact=set();self.numeric=set();self.rows=0
        for cid,prompt,a,b in candidates:
            k=key(a,b)
            if type(cid) is not str or not cid or cid in self.pairs.values() or k in self.pairs:
                raise ValueError("duplicate candidate identity or operand pair")
            n=normalized(prompt)
            if n in self.prompts:raise ValueError("duplicate prompt")
            self.prompts[n]=cid;self.pairs[k]=cid
            self.adj[k[0]].add(k[1]);self.adj[k[1]].add(k[0])
    def add(self,row):
        # The baseline intentionally checks only prompt text equality.
        words=record_words(row)
        if type(row) is dict and type(row.get("prompt")) is str:
            cid=self.prompts.get(normalized(row["prompt"]))
            if cid is not None:self.exact.add(cid)
        seen=set()
        for alternatives in words:
            for x in alternatives:
                if x not in self.adj:continue
                for y in self.adj[x].intersection(seen):
                    self.numeric.add(self.pairs[tuple(sorted((x,y)))])
            # Alternatives for the SAME token do not form an operand pair.
            seen.update(alternatives)
        self.rows+=1
    def rejected(self):
        return self.exact | self.numeric
    def summary(self):
        return dict(rows=self.rows,candidates=len(self.pairs),baseline_exact_rejected=len(self.exact),
                    numeric_rejected=len(self.numeric),combined_rejected=len(self.rejected()),
                    additional_rejected=len(self.numeric-self.exact),clearance=False)

def word_carry(a,b):
    key(a,b) # bounds only
    return int((a&MASK)+(b&MASK)>MASK)
