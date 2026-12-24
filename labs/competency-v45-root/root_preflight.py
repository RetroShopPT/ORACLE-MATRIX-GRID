"""Read-only V45 candidate provenance preflight; not a training or promotion gate.

The caller supplies a trusted, previously captured head report digest and scope.
An explicit fresh-root record is required; chronology is not evidence.
This verifies artifacts, not dataset independence or actual learning.
"""
import hashlib
import json
import re
from pathlib import Path

NAME = re.compile(r"continuous-[0-9]{6}\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")
FILES = ("adapter_config.json", "adapter_model.safetensors")
IDENTITY = ("domain", "evaluation_scope", "model", "revision",
            "curriculum_generation", "bank_sha256")
SPLITS = ("train", "validation", "test")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def unique_members(pairs):
    """Reject repeated decoded names in each object, before schema checks."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_member")
        result[key] = value
    return result


def checked_file(path, parent):
    if path.is_symlink() or not path.is_file() or path.resolve().parent != parent.resolve():
        raise ValueError("invalid_file")
    return path


def read_report(path, parent):
    with checked_file(path,parent).open("rb") as f:
        raw=f.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError("report_budget")
    return raw


def hash_artifact(path,parent):
    h=hashlib.sha256()
    with checked_file(path,parent).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()


def identify(runs, run, expected_sha, scope, limit=32):
    """No mutation; expected_sha must be captured independently by the caller."""
    seen, shards = set(), set()
    depth = 0
    expected_artifacts = None
    status, reason = "blocked", "unknown"
    try:
        if not isinstance(expected_sha,str) or not HEX.fullmatch(expected_sha):
            raise ValueError("head_pin_required")
        if not isinstance(scope,dict) or set(scope) != set(IDENTITY) or any(scope[k] is None for k in IDENTITY):
            raise ValueError("scope_required")
        if scope["domain"]!="arm64" or scope["evaluation_scope"]!="v45_translate":
            raise ValueError("unsupported_scope")
        runs=Path(runs)
        if runs.is_symlink() or not runs.is_dir():
            raise ValueError("invalid_runs")
        for _ in range(limit):
            if not isinstance(run,str) or not NAME.fullmatch(run) or run in seen:
                raise ValueError("invalid_or_cyclic_run")
            seen.add(run)
            p=runs/run
            if p.is_symlink() or not p.is_dir() or p.resolve().parent != runs.resolve():
                raise ValueError("invalid_run_directory")
            raw=read_report(p/"report.json",p)
            if digest(raw)!=expected_sha:
                raise ValueError("report_pin_mismatch")
            row=json.loads(raw, object_pairs_hook=unique_members)
            if not isinstance(row,dict):
                raise ValueError("invalid_report")
            if any(type(row.get(k)) is not type(scope[k]) or row.get(k)!=scope[k] for k in IDENTITY):
                raise ValueError("scope_mismatch")
            if row.get("accepted_experimental") is not True or row.get("adapter_saved") is not True or row.get("promoted") is not False:
                raise ValueError("not_saved_unpromoted_experiment")
            if row.get("practice_replay_ids")!=[]:
                raise ValueError("replay_not_supported")
            shard=row.get("continuous_shard")
            if type(shard) is not int or shard<0 or shard in shards:
                raise ValueError("invalid_or_repeated_shard")
            shards.add(shard)
            split=row.get("batch_split_sha256")
            if not isinstance(split,dict) or set(split)!=set(SPLITS) or any(not isinstance(v,str) or not HEX.fullmatch(v) for v in split.values()) or len(set(split.values()))!=3:
                raise ValueError("invalid_split_fingerprints")
            # JSON booleans and floating-point values compare equal to some ints
            # in Python. Provenance counts and shard identifiers must be integers.
            train, presentations, epochs = row.get("train"), row.get("train_presentations"), row.get("epochs")
            train_shards = row.get("train_shards")
            if (type(train) is not int or train != 80
                or type(presentations) is not int or presentations != 80
                or type(epochs) is not int or epochs != 1
                or type(train_shards) is not list or len(train_shards) != 1
                or type(train_shards[0]) is not int or train_shards[0] != shard):
                raise ValueError("unsupported_training_scope")
            a=p/"adapter"
            if a.is_symlink() or not a.is_dir() or a.resolve().parent!=p.resolve():
                raise ValueError("invalid_adapter_directory")
            artifact={name:hash_artifact(a/name,a) for name in FILES}
            if expected_artifacts is not None and artifact!=expected_artifacts:
                raise ValueError("parent_artifact_mismatch")
            depth+=1
            lin=row.get("lineage")
            if lin is None:
                reason="legacy_no_explicit_root" if row.get("prior_experimental") is False else "legacy_missing_parent"
                break
            if not isinstance(lin,dict) or type(lin.get("schema")) is not int or lin["schema"]!=1 or lin.get("artifacts")!=artifact:
                raise ValueError("invalid_lineage_or_artifacts")
            mode,parent=lin.get("mode"),lin.get("parent")
            if mode=="fresh" and "parent" in lin and parent is None and row.get("prior_experimental") is False:
                status,reason="verified_artifact_lineage","explicit_fresh_root"
                break
            if mode!="inherited" or row.get("prior_experimental") is not True or not isinstance(parent,dict) or set(parent)!={"run","report_sha256","artifacts"}:
                raise ValueError("invalid_parent_record")
            run,expected_sha,expected_artifacts=parent["run"],parent["report_sha256"],parent["artifacts"]
            if not isinstance(expected_sha,str) or not HEX.fullmatch(expected_sha) or not isinstance(expected_artifacts,dict) or set(expected_artifacts)!=set(FILES):
                raise ValueError("invalid_parent_fingerprints")
        else:
            raise ValueError("depth_limit")
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
        reason=str(e) if type(e) is ValueError and re.fullmatch(r"[a-z_]+",str(e)) else "unreadable_or_invalid"
        status="blocked"
    return {"status":status,"reason":reason,"depth":depth,
            "model_evaluation":False,"training":False,"promoted":False,
            "independence_verified":False}
