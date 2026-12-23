"""Experimental, local-only checkpoint for exact-answer probes.

Caller owns the existing resource lease and must supply a live guard. No
dispatch, locking of production resources, training, or model selection here.
A resumed run retains accuracy evidence, but never pools latency across sessions.
"""
import json
import math
import os
import re
from pathlib import Path
import sqlite3
import uuid
import ollama_residency as gpu

IDENTITY = ("node", "engine_revision", "model_revision", "device", "execution_config")
ALLOWED = frozenset(("id", "domain", "completed", "correct", "diagnostic",
                     "finish", "tokens", "tokens_per_second", "ttft_ms", "total_ms", "error", "resident_before", "resident_after", *gpu.METRICS))

def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

def _unique_checkpoint_object(pairs):
    """Do not let a later JSON field obscure conflicting durable evidence."""
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("ambiguous checkpoint JSON field")
        obj[key] = value
    return obj


def _invalid_checkpoint_constant(_):
    raise ValueError("non-JSON checkpoint constant")


def validate_protocol4_terminal(row, timing):
    """Check internally consistent admitted evidence, not model attestation.

    The probe only checkpoints terminal responses, never transport failures.
    A resumed report redacts timing; its underlying checkpoint retains it.
    """
    finished = row.get("finish") == "stop"
    if (row["completed"] != finished or
            (row["diagnostic"] == "incomplete") == finished or
            row["diagnostic"] == "api_error" or row.get("error") is not None):
        raise ValueError("contradictory terminal response evidence")
    if timing:
        total, first = row.get("total_ms"), row.get("ttft_ms")
        if total is None or (first is not None and first > total):
            raise ValueError("missing or contradictory terminal timing")
    elif any(row.get(k) is not None for k in ("ttft_ms", "total_ms", "tokens_per_second")):
        raise ValueError("cross-session timing must remain redacted")


def validate(row, expected, residency=None, *, timing=True):
    if (type(row) is not dict or set(row)-ALLOWED or
        row.get("id") != expected["id"] or row.get("domain") != expected["domain"] or
        type(row.get("completed")) is not bool or type(row.get("correct")) is not bool or
        row.get("diagnostic") not in ("incomplete","exact","empty","format_numeric_match","wrong_integer","format_possible_match","non_exact_or_ambiguous","api_error") or
        row["correct"] != (row["completed"] and row["diagnostic"] == "exact")):
        raise ValueError("invalid or unmatched checkpoint row")
    for k in ("ttft_ms", "total_ms", "tokens_per_second", "tokens"):
        v=row.get(k)
        if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or v<0):
            raise ValueError("invalid checkpoint metric")
    if row.get("finish") not in (None,"stop","length","tool_calls","content_filter","load","unload","function_call"):
        raise ValueError("unknown finish status")
    if "resident_before" in row and row["resident_before"] not in ("cold","resident"):
        raise ValueError("invalid observed residency")
    if residency == gpu.CONTRACT:
        if row.get("resident_after") != "resident":
            raise ValueError("post-response evidence missing")
        gpu.validate_metrics(row, 1024)
        validate_protocol4_terminal(row, timing)
    elif any(k in row for k in ("resident_after", *gpu.METRICS)):
        raise ValueError("unbound GPU residency evidence")
    error=row.get("error")
    if error is not None and (type(error) is not str or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}",error)):
        raise ValueError("invalid error class")
    return row

class ProbeCheckpoint:
    def __init__(self, path, identity):
        if set(identity)!=set(IDENTITY) or any(type(identity[k]) is not str or not identity[k] for k in IDENTITY):
            raise ValueError("complete pinned execution identity required")
        d=identity["model_revision"]
        if len(d)!=64 or any(c not in "0123456789abcdef" for c in d):
            raise ValueError("model revision must be verified SHA256")
        self.identity=dict(identity)
        self.path=Path(path)
        # Exclusive initial file creation; do not silently initialize an existing
        # empty/corrupt/non-checkpoint file. An interrupted create remains evidence.
        try:
            fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        except FileExistsError:
            fresh=False
        else:
            os.close(fd);fresh=True
        self.db=sqlite3.connect(self.path,timeout=0)
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            if fresh:
                with self.db:
                    self.db.execute("CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), scope TEXT NOT NULL)")
                    self.db.execute("CREATE TABLE cases (ordinal INTEGER PRIMARY KEY, session TEXT NOT NULL, row_json TEXT NOT NULL)")
            else:
                tables={r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if tables!={"meta","cases"}:raise ValueError("not a checkpoint")
            self.fresh=fresh
        except BaseException:
            self.db.close();raise
        self.session=None
    def __enter__(self):return self
    def __exit__(self,*_):self.db.close()
    def begin(self, expected, scope):
        if self.session is not None:raise ValueError("one run per checkpoint handle")
        scope=canonical({"schema":1,"identity":self.identity,"probe":scope})
        with self.db:
            old=self.db.execute("SELECT scope FROM meta WHERE id=1").fetchone()
            if old is None:
                if not self.fresh:raise ValueError("incomplete checkpoint initialization")
                self.db.execute("INSERT INTO meta VALUES (1,?)",(scope,))
            elif old[0]!=scope:
                raise ValueError("checkpoint execution identity/suite mismatch")
        residency=json.loads(scope)["probe"].get("residency_contract")
        saved=list(self.db.execute("SELECT ordinal,session,row_json FROM cases ORDER BY ordinal"))
        if len(saved)>len(expected):raise ValueError("checkpoint too long")
        rows=[]
        prior_session=None
        closed_sessions=set()
        decoder=json.JSONDecoder(object_pairs_hook=_unique_checkpoint_object,
                                 parse_constant=_invalid_checkpoint_constant)
        for i,(ordinal,session,data) in enumerate(saved):
            if ordinal!=i or not session:raise ValueError("checkpoint is not a contiguous prefix")
            row=validate(decoder.decode(data) if isinstance(data,str) else
                         json.loads(data,object_pairs_hook=_unique_checkpoint_object,
                                    parse_constant=_invalid_checkpoint_constant),
                         expected[i],residency)
            if residency:
                new=session!=prior_session
                if new and session in closed_sessions:
                    raise ValueError("noncontiguous residency session")
                if row.get("resident_before")!=("cold" if new else "resident"):
                    raise ValueError("invalid persisted residency sequence")
                if new and prior_session is not None:
                    closed_sessions.add(prior_session)
                prior_session=session
            rows.append(row)
        self.expected=expected
        self.next=len(rows)
        self.session_start=self.next
        self.residency=residency
        self.session=uuid.uuid4().hex
        return rows
    def append(self,row):
        if self.session is None or self.next>=len(self.expected):
            raise ValueError("checkpoint not initialized or already complete")
        row=validate(row,self.expected[self.next],self.residency)
        if self.residency and row.get("resident_before")!=(
                "cold" if self.next==self.session_start else "resident"):
            raise ValueError("invalid observed residency sequence")
        with self.db:
            # PK rejects a competing stale writer. External lease is still
            # mandatory: no checkpoint can prevent duplicate model execution.
            self.db.execute("INSERT INTO cases VALUES (?,?,?)",
                            (self.next,self.session,canonical(row)))
        self.next+=1
    def sessions(self):
        return self.db.execute("SELECT COUNT(DISTINCT session) FROM cases").fetchone()[0]
