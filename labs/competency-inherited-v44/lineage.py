"""Read-only verification of a single inherited experimental LoRA lineage.

Fail closed before model loading; no adapter is modified or promoted.
"""
import hashlib
import json
import re
from pathlib import Path

ARTIFACTS=("adapter_config.json","adapter_model.safetensors")
NAME=re.compile(r"continuous-[0-9]{6}")

def sha(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or symlinked artifact")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def verified_dir(runs,name):
    if not isinstance(name,str) or not NAME.fullmatch(name):
        raise ValueError("invalid run name")
    path=Path(runs)/name
    if path.is_symlink() or not path.is_dir() or path.resolve().parent!=Path(runs).resolve():
        raise ValueError("invalid run directory")
    return path

def artifact_hashes(path):
    p=path/"adapter"
    if p.is_symlink() or not p.is_dir():
        raise ValueError("invalid adapter directory")
    return {f:sha(p/f) for f in ARTIFACTS}

def precondition(report,revision,scope="v44_m68k"):
    if scope not in ("v44_m68k", "v42_project_traces"):
        raise ValueError("unsupported experiment scope")
    if not (report.get("evaluation_scope")==scope
            and report.get("domain")=="m68k"
            and report.get("revision")==revision
            and report.get("accepted_experimental") is True
            and report.get("adapter_saved") is True
            and report.get("promoted") is False
            and report.get("practice_replay_ids")==[]):
        raise ValueError("unsupported experiment provenance")

def verify(runs,child_name,expected_child_sha,revision,previous):
    child=verified_dir(runs,child_name)
    child_path=child/"report.json"
    if sha(child_path)!=expected_child_sha:
        raise ValueError("candidate report fingerprint mismatch")
    c=json.loads(child_path.read_bytes())
    precondition(c,revision)
    if c.get("prior_experimental") is not True:
        raise ValueError("inherited candidate required")
    lin=c.get("lineage")
    if not isinstance(lin,dict) or lin.get("schema")!=1 or lin.get("mode")!="inherited":
        raise ValueError("missing inherited lineage")
    pmeta=lin["parent"]
    parent=verified_dir(runs,pmeta["run"])
    if parent==child:
        raise ValueError("cyclic lineage")
    ppath=parent/"report.json"
    ph=sha(ppath)
    if ph!=pmeta["report_sha256"]:
        raise ValueError("parent report fingerprint mismatch")
    p=json.loads(ppath.read_bytes())
    precondition(p,revision)
    if p.get("prior_experimental") is not False or p.get("lineage") is not None:
        raise ValueError("additional ancestor unsupported")
    if p["model"]!=c["model"] or p["curriculum_generation"]!=c["curriculum_generation"] or p["bank_sha256"]!=c["bank_sha256"]:
        raise ValueError("model or curriculum mismatch")
    if p["continuous_shard"]==c["continuous_shard"]:
        raise ValueError("same training shard")
    if artifact_hashes(parent)!=pmeta["artifacts"] or artifact_hashes(child)!=lin["artifacts"]:
        raise ValueError("adapter artifact mismatch")
    if (previous.get("candidate")!=parent.name or previous.get("report_sha256")!=ph
            or previous.get("adapter_sha256")!=pmeta["artifacts"]["adapter_model.safetensors"]
            or previous.get("status")!="evaluated"):
        raise ValueError("prior independent evaluation fingerprint mismatch")
    return dict(parent=parent.name,child=child.name,parent_report_sha256=ph,
                child_report_sha256=expected_child_sha,parent_artifacts=pmeta["artifacts"],
                child_artifacts=lin["artifacts"],revision=revision,source="one fresh parent, one inherited child")


