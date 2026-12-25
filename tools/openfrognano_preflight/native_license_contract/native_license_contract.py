"""Offline evidence comparison for the pinned native converter dependencies.

No upstream code execution, wheel download, installation, or gate changes.
This proves consistency of source declarations with hash-bound METADATA, not
that the wheel contains the declared files or that its binary is cleared.
"""
import argparse
import ast
import hashlib
import json
import re
import time
import tomllib
from email import policy
from email.parser import BytesParser
from pathlib import Path, PurePosixPath

EVIDENCE_SHA256 = "051f75939b962d2c8f15e772f1ccf9c1460ab66b7c34e951931eb40c2c40b858"
NATIVE = ("numpy", "regex", "torch")
PIN_KEYS = ("name", "version", "filename", "sha256", "metadata_sha256")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def demand(ok, reason):
    if not ok:
        raise ValueError(reason)

def read_evidence(raw):
    demand(sha(raw) == EVIDENCE_SHA256, "evidence_digest")
    return json.loads(raw)

def textnorm(s):
    # Header continuation indentation and line endings are not substantive.
    return " ".join(s.split())

def single(meta, field, required=True):
    vals = meta.get_all(field, [])
    demand(len(vals) == 1 if required else len(vals) <= 1, "header:" + field)
    return vals[0] if vals else None

def source_blob(raw, item):
    demand(len(raw) == item["bytes"] and sha(raw) == item["sha256"],
           "source_sha:" + item["name"])
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    demand(blob == item["blob"], "source_blob:" + item["name"])
    return raw.decode("utf-8")

def parse_metadata(raw, pinned):
    demand(sha(raw) == pinned["metadata_sha256"], "metadata_digest:" + pinned["name"])
    meta = BytesParser(policy=policy.compat32).parsebytes(raw, headersonly=True)
    demand(single(meta, "Name").lower() == pinned["name"] and
           single(meta, "Version") == pinned["version"], "metadata_identity")
    return meta

def validate_files(files):
    demand(isinstance(files, list) and files, "empty_license_files")
    seen=set()
    for f in files:
        p = PurePosixPath(f)
        demand(isinstance(f,str) and f and not p.is_absolute() and
               ".." not in p.parts and "\\" not in f and ":" not in f and
               f == p.as_posix(), "unsafe_license_path")
        demand(f.casefold() not in seen, "duplicate_license_path")
        seen.add(f.casefold())
    return set(files)

def expression_and_files(meta, project):
    expression = single(meta, "License-Expression")
    demand(expression == project["license"], "license_expression_mismatch")
    # Keep compound expression intact; never flatten AND/OR/WITH.
    expected = validate_files(project["license-files"])
    observed = validate_files(meta.get_all("License-File", []))
    demand(expected == observed, "license_files_mismatch")
    return len(expected)

def numpy_contract(meta, source):
    license_text = single(meta, "License")
    expected = source["numpy"] + "\n----\n" + source["numpy-bundled"] + source["numpy-win"]
    demand(textnorm(license_text) == textnorm(expected), "numpy_full_notice_mismatch")
    # The pinned pre-build script appends source and platform notices, while
    # wheel repair is configured to bring in DLLs. Static witness, not execution.
    before = source["numpy-before-build"]
    demand("LICENSES_bundled.txt >>" in before and "LICENSE_win32.txt >>" in before,
           "numpy_append_witness")
    win = tomllib.loads(source["numpy-pyproject"])["tool"]["cibuildwheel"]["windows"]
    demand("repair_windows.sh" in win["repair-wheel-command"] and
           "delvewheel repair" in source["numpy-repair"], "numpy_repair_witness")
    declarations = [x.strip()[6:] for x in license_text.splitlines()
                    if x.strip().startswith("Name: ")]
    return declarations

def regex_sources(setup):
    tree = ast.parse(setup)
    ext = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and
           isinstance(n.func, ast.Name) and n.func.id == "Extension"]
    demand(len(ext) == 1 and len(ext[0].args) >= 2, "regex_extension_witness")
    demand(ast.literal_eval(ext[0].args[0]) == "regex._regex", "regex_extension_name")
    files = ast.literal_eval(ext[0].args[1])
    demand(files == ["src/_regex.c", "src/_regex_unicode.c"], "regex_source_list")
    return files

def alias_identity(alias):
    demand(alias["metadata_repo_id"].isdigit() and
           alias["metadata_repo_id"] == alias["canonical_repo_id"] and
           alias["canonical_for_both"] == alias["canonical_repo"], "repo_alias_identity")
    return True

def check_lock(evidence, raw):
    demand(sha(raw) == evidence["alternative_report_sha256"], "alternative_report_digest")
    rows = json.loads(raw)["wheels"]
    found = {}
    for r in rows:
        demand(r["name"] not in found, "duplicate_pin")
        found[r["name"]] = {k:r[k] for k in PIN_KEYS}
    for r in evidence["pins"]:
        demand(found.get(r["name"]) == r, "pin_mismatch:" + r["name"])

def run(root, lock=None):
    begin=time.perf_counter()
    evidence=read_evidence((root/"native-evidence.json").read_bytes())
    if lock is not None:
        check_lock(evidence, lock.read_bytes())
    pins={x["name"]:x for x in evidence["pins"]}
    source={}
    for item in evidence["sources"]:
        name=item["name"]
        demand(re.fullmatch(r"[a-z0-9-]+",name) and name not in source, "source_name")
        source[name]=source_blob((root/"source-witness"/(name+".txt")).read_bytes(),item)
    md={n:parse_metadata((root/"sidecars"/(n+".metadata")).read_bytes(),pins[n]) for n in NATIVE}
    numpy=numpy_contract(md["numpy"],source)
    regex_project=tomllib.loads(source["regex-pyproject"])["project"]
    regex=expression_and_files(md["regex"],regex_project)
    demand(regex_project["version"]==pins["regex"]["version"], "regex_version")
    rfiles=regex_sources(source["regex-setup"])
    torch_project=tomllib.loads(source["torch-pyproject"])["project"]
    torch=expression_and_files(md["torch"],torch_project)
    alias=alias_identity(evidence["alias"])
    return {"source_files_verified":len(source),"source_bytes_verified":sum(x["bytes"] for x in evidence["sources"]),
            "metadata_files_verified":len(md),"metadata_bytes_verified":sum((root/"sidecars"/(n+".metadata")).stat().st_size for n in NATIVE),
            "numpy_full_notice_match":True,"numpy_named_notices":numpy,
            "regex_expression_and_files_match":True,"regex_license_files_declared":regex,
            "regex_extension_sources":rfiles,"torch_expression_and_files_match":True,
            "torch_license_files_declared":torch,"mpmath_repository_identity_verified":alias,
            "source_contracts_completed":3,"baseline_full_source_contracts":0,
            "artifact_contents_verified":False,"artifact_clearance_count":0,
            "wheel_download_authorized":False,"installed":False,"converter_executed":False,
            "observed_lock_verified":lock is not None,"seconds":time.perf_counter()-begin}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path(__file__).parent)
    p.add_argument("--lock",type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.root,args.lock),sort_keys=True))
