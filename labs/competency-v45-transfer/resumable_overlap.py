"""Resumable, single-source JSONL overlap screen; experimental/evaluation only.

No file discovery, training, inference, or clearance. The caller must pin the
trusted engine, candidate pool, source snapshot and previous committed receipt,
hold existing leases, and publish each returned receipt once. The trusted tip
must come from independent readback, not from an untrusted checkpoint itself.
An interruption before publication discards only the uncommitted batch.
"""
import hashlib
import json
import re
from numeric_overlap import Screen

MAX_SOURCE = 32 * 1024 * 1024
MAX_LINE = 128 * 1024
MAX_BATCH = 8192
_SHA = re.compile(r"[0-9a-f]{64}")
FIELDS = {"schema","source_sha256","source_bytes","source_id","engine_sha256",
          "candidate_sha256","line_count","next_line","rows","exact","numeric",
          "previous_sha256","complete","clearance"}

def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True,
                       allow_nan=False) + "\n").encode("utf-8")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def _pairs(items):
    result={}
    for k,v in items:
        if k in result:
            raise ValueError("duplicate key")
        result[k]=v
    return result

def _constant(_):
    raise ValueError("nonfinite JSON")

def decode(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=_pairs,
                      parse_constant=_constant)

def _sha(v):
    return type(v) is str and _SHA.fullmatch(v) is not None

class Snapshot:
    """Immutable bytes and physical line offsets, identical splitlines to parent."""
    def __init__(self, raw, source_id, engine_sha256, candidates):
        if type(raw) is not bytes or len(raw)>MAX_SOURCE:
            raise ValueError("source budget")
        if type(source_id) is not int or not 0<=source_id<512 or not _sha(engine_sha256):
            raise ValueError("source identity")
        # Freeze independent from caller's mutable outer list.
        self.candidates=tuple(tuple(c) for c in candidates)
        Screen(self.candidates)
        self.ids={c[0] for c in self.candidates}
        self.lines=tuple(raw.splitlines())
        self.identity={"schema":1,"source_sha256":digest(raw), "source_bytes":len(raw),
                       "source_id":source_id,"engine_sha256":engine_sha256,
                       "candidate_sha256":digest(encode(self.candidates)),
                       "line_count":len(self.lines)}
    def _restore(self, previous, tip):
        s=Screen(self.candidates)
        if previous is None:
            if tip is not None:
                raise ValueError("unexpected tip")
            return s,0
        if type(previous) is not bytes or len(previous)>1024*1024 or not _sha(tip) or digest(previous)!=tip:
            raise ValueError("checkpoint pin")
        p=decode(previous)
        if type(p) is not dict or set(p)!=FIELDS:
            raise ValueError("checkpoint schema")
        if any(type(p[k]) is not type(v) or p[k]!=v for k,v in self.identity.items()):
            raise ValueError("checkpoint scope")
        i=p["next_line"]; n=p["rows"]
        if type(i) is not int or type(n) is not int or not 0<=n<=i<=len(self.lines):
            raise ValueError("checkpoint cursor")
        if type(p["complete"]) is not bool or p["complete"]!=(i==len(self.lines)) or p["clearance"] is not False:
            raise ValueError("checkpoint flags")
        if p["previous_sha256"] is not None and not _sha(p["previous_sha256"]):
            raise ValueError("checkpoint predecessor")
        for field in ("exact","numeric"):
            v=p[field]
            if type(v) is not list or any(type(x) is not str or x not in self.ids for x in v) or v!=sorted(set(v)):
                raise ValueError("checkpoint match set")
            setattr(s,field,set(v))
        s.rows=n
        if p["complete"]:
            raise ValueError("source already completed")
        return s,i
    def advance(self, previous=None, *, tip=None, max_lines=4096, guard=lambda: None):
        if type(max_lines) is not int or not 1<=max_lines<=MAX_BATCH:
            raise ValueError("batch budget")
        guard()
        s,start=self._restore(previous,tip)
        end=min(start+max_lines,len(self.lines))
        for i in range(start,end):
            if (i-start)%256==0:
                guard()
            line=self.lines[i]
            if len(line)>MAX_LINE:
                raise ValueError("line budget")
            if line.strip():
                # Any malformed/unsupported row aborts the entire uncommitted
                # batch. No partial cursor or false clean result is returned.
                s.add(decode(line))
        guard()
        return dict(self.identity,next_line=end,rows=s.rows,
                    exact=sorted(s.exact),numeric=sorted(s.numeric),
                    previous_sha256=tip,complete=end==len(self.lines),clearance=False)
