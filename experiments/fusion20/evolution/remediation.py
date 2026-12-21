"""Bounded local remediation for synthetic practice-only queues.

Caller owns the existing coordinator and XLD locks and checks resource gates.
No generated code, model promotion, training ingestion, task enablement or
stale-lock removal. Only a verified label correction may edit original data.
"""
import copy
import hashlib
import json
import os
import tempfile
from pathlib import Path

DOMAINS=("arm64","m68k")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):return json.dumps(value,ensure_ascii=True,sort_keys=True).encode("utf-8")
def atomic_bytes(path,raw):
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix=".repair-",delete=False) as f:
        tmp=Path(f.name)
        try:f.write(raw);f.flush();os.fsync(f.fileno())
        except BaseException:tmp.unlink(missing_ok=True);raise
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def verify(pack,domain,generate,trace):
    if not isinstance(pack,dict) or pack.get("practice_only") is not True or pack.get("domain")!=domain or type(pack.get("seed")) is not int:
        raise ValueError("unverified provenance")
    rows=pack.get("rows")
    expected=generate(domain,pack["seed"])
    if not isinstance(rows,list) or len(rows)!=30 or len(expected)!=30:raise ValueError("row count")
    for row,want in zip(rows,expected):
        if not isinstance(row,dict) or set(row)!=set(want) or any(row[k]!=want[k] for k in want if k!="answer"):
            raise ValueError("non-label data differs from deterministic generator")
        result=trace(want["prompt"])
        if not isinstance(result,dict) or result.get("answer")!=want["answer"]:
            raise ValueError("references disagree")
    return expected

def repair_labels(path,domain,generate,trace,allowed=lambda:True):
    if path.is_symlink() or not path.is_file():return {"status":"blocked","reason":"not_regular_file"}
    raw=path.read_bytes()
    try:
        pack=json.loads(raw);expected=verify(pack,domain,generate,trace)
    except (ValueError,TypeError,KeyError,AttributeError):
        return {"status":"blocked","reason":"provenance_or_reference_mismatch","domain":domain}
    bad=[i for i,(r,w) in enumerate(zip(pack["rows"],expected)) if r["answer"]!=w["answer"] or not isinstance(r["answer"],str)]
    if not bad:return {"status":"healthy","domain":domain,"correct":30}
    candidate=copy.deepcopy(pack)
    for i in bad:candidate["rows"][i]["answer"]=expected[i]["answer"]
    verify(candidate,domain,generate,trace)
    if not allowed():return {"status":"deferred","reason":"priority_changed"}
    directory=path.parent/"remediation-backups"
    directory.mkdir(exist_ok=True)
    backup=directory/(path.name+"."+sha(raw)+".bak")
    try:
        with backup.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    except FileExistsError:pass
    if backup.is_symlink() or backup.read_bytes()!=raw:raise ValueError("backup mismatch")
    if path.read_bytes()!=raw:return {"status":"deferred","reason":"concurrent_change"}
    atomic_bytes(path,encoded(candidate))
    try:
        checked=json.loads(path.read_bytes());expected=verify(checked,domain,generate,trace)
        if checked!=candidate or checked["rows"]!=expected:raise ValueError("post-check failed")
    except Exception:
        atomic_bytes(path,raw);return {"status":"rolled_back","domain":domain}
    return {"status":"repaired","domain":domain,"correct_before":30-len(bad),"correct_after":30,
            "labels_fixed":len(bad),"backup_sha256":sha(raw),"training":False,"promoted":False}

def attempt(here,checks,weak,generate,trace,allowed=lambda:True):
    # At most one action; prioritize invalid evidence over learning requests.
    for domain in DOMAINS:
        if checks.get(domain,{}).get("status")=="review":
            return repair_labels(here/(domain+"-practice.json"),domain,generate,trace,allowed)
    # A model failure is not a label failure. Record a deduplicated request
    # for a different verified method; do not loop another failed training.
    for domain,scope in weak:
        if domain not in DOMAINS or not isinstance(scope,str) or not scope.startswith("v"):continue
        fingerprint=sha(encoded([domain,scope,"no_verified_gain","v1"]))
        directory=here/"remediation-queue";path=directory/(fingerprint+".json")
        if path.exists():continue
        if not allowed():return {"status":"deferred","reason":"priority_changed"}
        directory.mkdir(exist_ok=True)
        request={"schema":1,"domain":domain,"scope":scope,"status":"pending_evaluation",
          "issue":"three_recent_candidates_without_accepted_gain",
          "strategy":"verified_decomposition_and_deterministic_reference; frozen independent evaluation",
          "training":False,"promoted":False,"practice_archived":False}
        try:
            with path.open("xb") as f:f.write(encoded(request));f.flush();os.fsync(f.fileno())
        except FileExistsError:continue
        return {"status":"remediation_queued","domain":domain,"scope":scope,"fingerprint":fingerprint}
    return {"status":"no_new_action"}
