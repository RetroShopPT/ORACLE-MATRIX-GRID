"""Bounded, deterministic transfer of an original synthetic paired fixture.

No private data, production directory, lease, or guard management. A caller
prepares this bundle offline, retains both independent digests, and uses a
new isolated staging path. Run the existing native guard and both leases
before executing the measured pair. Never materialize on an existing path.
"""
from pathlib import Path
from base64 import b64encode, b64decode
from resumable_overlap import digest, encode, decode
from resume_directory import _checked, _stable_read
from prepared_native_pair import LABELS, NAMES, MAX_FILE, _read_inventory

MAX_BUNDLE=8*1024*1024
MAX_MANIFEST=16384
# Fixed original synthetic fixture from PR75; never accepts arbitrary sources.
SYNTHETIC_MANIFEST_SHA="52fa4bd16e2a60adcdf1ad3cd416e38e84b9577fd0c5d80c731c3b7a10b8d587"
KEYS={f"{kind}/{name}" for kind,names in NAMES.items() for name in names}

def _manifest(raw,expected):
    if (type(raw) is not bytes or len(raw)>MAX_MANIFEST or expected!=SYNTHETIC_MANIFEST_SHA or digest(raw)!=expected):
        raise ValueError("manifest pin")
    doc=decode(raw)
    if (type(doc) is not dict or set(doc)!={"schema","synthetic","source","inventory"}
            or type(doc["schema"]) is not int or doc["schema"]!=1 or doc["synthetic"] is not True
            or type(doc["source"]) is not dict or type(doc["inventory"]) is not dict
            or set(doc["inventory"])!={f"{label}-{key}" for label in LABELS for key in KEYS}):
        raise ValueError("manifest structure")
    for key in KEYS:
        if doc["inventory"]["baseline-"+key]!=doc["inventory"]["candidate-"+key]:
            raise ValueError("nonidentical fixture arms")
    return doc

def build_bundle(root,manifest_raw,manifest_sha):
    """Deduplicate identical arms only after stable exact inventory check."""
    root=Path(root);doc=_manifest(manifest_raw,manifest_sha)
    if _read_inventory(root,lambda:None)!=doc["inventory"]:
        raise ValueError("fixture mismatch")
    files={}
    for key in sorted(KEYS):
        raw,_=_stable_read(root/("baseline-"+key),MAX_FILE)
        other,_=_stable_read(root/("candidate-"+key),MAX_FILE)
        if raw!=other or digest(raw)!=doc["inventory"]["baseline-"+key]:
            raise ValueError("nonidentical fixture bytes")
        files[key]=b64encode(raw).decode("ascii")
    bundle=encode({"schema":1,"synthetic":True,"manifest_sha256":manifest_sha,"files":files})
    if len(bundle)>MAX_BUNDLE:raise ValueError("bundle limit")
    return bundle,digest(bundle)

def materialize_bundle(root,bundle,expected_bundle_sha,manifest_raw,manifest_sha):
    """Validate all inputs before creating anything; never reuse partial paths."""
    doc=_manifest(manifest_raw,manifest_sha)
    if type(bundle) is not bytes or len(bundle)>MAX_BUNDLE or digest(bundle)!=expected_bundle_sha:
        raise ValueError("bundle pin")
    data=decode(bundle)
    if (type(data) is not dict or set(data)!={"schema","synthetic","manifest_sha256","files"}
            or type(data["schema"]) is not int or data["schema"]!=1 or data["synthetic"] is not True
            or data["manifest_sha256"]!=manifest_sha or type(data["files"]) is not dict
            or set(data["files"])!=KEYS or encode(data)!=bundle):
        raise ValueError("bundle structure")
    files={}
    for key,value in data["files"].items():
        if type(value) is not str or len(value)>4*((MAX_FILE+2)//3):
            raise ValueError("file limit")
        try:raw=b64decode(value,validate=True)
        except (ValueError,TypeError) as e:raise ValueError("base64") from e
        if len(raw)>MAX_FILE or b64encode(raw).decode("ascii")!=value or digest(raw)!=doc["inventory"]["baseline-"+key]:
            raise ValueError("file pin")
        files[key]=raw
    root=Path(root).absolute()
    for path in root.parents:_checked(path,directory=True)
    root.mkdir(exist_ok=False)
    for label in LABELS:
        for kind,names in NAMES.items():
            (root/f"{label}-{kind}").mkdir()
            for name in names:
                key=f"{kind}/{name}"
                with (root/(label+"-"+key)).open("xb") as f:f.write(files[key])
    if _read_inventory(root,lambda:None)!=doc["inventory"]:
        raise ValueError("destination readback")
    return {"files":len(files)*len(LABELS),"unique_blobs":len(files),"manifest_sha256":manifest_sha,"bundle_sha256":expected_bundle_sha}
