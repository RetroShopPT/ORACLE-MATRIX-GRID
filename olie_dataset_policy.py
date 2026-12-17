"""OLIE v4 compact provenance and dataset gates, local-only and fail-closed.

This policy audits synthetic trusted examples. It does not authorize use of
external model output or private project code for training.
"""
import hashlib
import json
import re
from target_curriculum import LANGS, normalize, semantic_pass

SOURCE_KINDS=("synthetic_verified", "project_verified", "external_approved")
SECRET_PATTERNS=[
    re.compile(r"-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----",re.I),
    re.compile(r"\b(?:sk-[a-zA-Z0-9_-]{16,}|gh[pousr]_[a-zA-Z0-9]{16,}|github_pat_[a-zA-Z0-9_]{20,})\b"),
    re.compile(r"\b(?:api[_-]?key|access[_-]?token|password|secret)\s*[:=]\s*['\"]?\S{8,}",re.I),
]

def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()

def classify(record,allow_project=False,allow_external=False):
    if not isinstance(record,dict) or set(record)!={"source_kind","source_ref","domain","prompt","answer","spec","split","training_allowed","license"}:
        return "rejected_schema"
    if record["source_kind"] not in SOURCE_KINDS:return "rejected_source"
    if record["domain"] not in LANGS:return "rejected_domain"
    if record["split"] not in ("train","validation","test"):return "rejected_split"
    if record["training_allowed"] is not True:return "rejected_permission"
    if not isinstance(record["source_ref"],str) or (record["source_kind"]=="synthetic_verified" and not record["source_ref"].startswith("synthetic://oracle/")):
        return "rejected_provenance"
    if record["source_kind"]=="project_verified" and not allow_project:return "rejected_private_source"
    if record["source_kind"]=="external_approved" and not allow_external:return "rejected_external_source"
    if record["source_kind"]=="external_approved" and record["license"] not in ("CC0-1.0","CC-BY-4.0","Apache-2.0"):
        return "rejected_external_license"
    if not isinstance(record["license"],str) or not record["license"]:return "rejected_license"
    for key in ("prompt","answer"):
        if not isinstance(record[key],str) or not 1<=len(record[key])<=512:return "rejected_size"
        if any(pattern.search(record[key]) for pattern in SECRET_PATTERNS):return "rejected_sensitive"
    if not isinstance(record["spec"],list) or len(record["spec"])!=3:return "rejected_spec"
    try:
        normalize(record["domain"],record["answer"])
        if not semantic_pass(record["domain"],record["answer"],record["spec"]):return "rejected_incorrect_answer"
    except (ValueError,TypeError,SyntaxError,KeyError):return "rejected_invalid_answer"
    return "eligible_synthetic" if record["source_kind"]=="synthetic_verified" else "requires_independent_review"

def from_curriculum(train,validation,test=None):
    """Produce explicit split manifests; no derived private or external material."""
    result=[]
    for split,rows in (("train",train),("validation",validation),("test",test or [])):
        for row in rows:
            record={"source_kind":"synthetic_verified", "source_ref":"synthetic://oracle/target-curriculum-v4",
                    "domain":row["family"],"prompt":row["prompt"],"answer":row["answer"],
                    "spec":row["spec"],"split":split,"training_allowed":True,"license":"synthetic-authored-local"}
            result.append(record)
    return result

def audit(records):
    if not isinstance(records,list) or len(records)>10000:raise ValueError("dataset budget")
    status={};unique={};overlap=[]
    for record in records:
        outcome=classify(record)
        status[outcome]=status.get(outcome,0)+1
        if outcome!="eligible_synthetic":continue
        digest=fingerprint({key:record[key] for key in ("domain","prompt","answer","spec")})
        group=fingerprint({key:record[key] for key in ("domain","spec")})
        if digest in unique:status["rejected_duplicate"]=status.get("rejected_duplicate",0)+1;continue
        unique[digest]=(record["split"],group)
    groups={}
    for split,group in unique.values():groups.setdefault(group,set()).add(split)
    for group,splits in groups.items():
        if len(splits)>1:overlap.append(group)
    if overlap:status["rejected_split_leakage"]=len(overlap)
    eligible=status.get("eligible_synthetic",0)-status.get("rejected_duplicate",0)
    valid=eligible>0 and not overlap and set(status)=={"eligible_synthetic"}
    return {"status":"validated_synthetic_manifest" if valid else "rejected_dataset",
            "total":len(records),"eligible_unique":eligible,
            "by_split":{split:sum(1 for s,g in unique.values() if s==split) for split in ("train","validation","test")},
            "findings":status,"manifest_sha256":fingerprint(records),
            "external_training":False,"private_project_training":False,"production_promotion":False,
            "notes":"Explicit train and validation only is not a three-way independent test; no implicit training license."}
