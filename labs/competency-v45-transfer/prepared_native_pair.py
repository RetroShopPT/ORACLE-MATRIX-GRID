"""Offline-only synthetic prefix preparation for the native paired pilot.

Prepare in a fresh isolated fixture directory, outside the GRID host.
The caller transports it intact to staging and pins the returned manifest
digest independently. The native caller still holds both leases, runs the
existing guard, and performs the complete timed recovery/append/recovery.
No private input, lock manipulation, or reuse of interrupted suffixes.
"""
from pathlib import Path
from native_pair import fixture, run_prepared_arm
from resume_directory import _checked, _stable_read, _identity
from checkpoint_pins import AggregateAnchor, capture_pin
from resumable_overlap import digest, encode, decode
from test_resume_directory import write_case

LABELS=("baseline","candidate")
NAMES={"journal":["source-manifest-private.json"]+[f"chunk-{n:04}.json" for n in range(1,7)],
       "authority":["pin-0005.json","pin-0006.json"]}
MAX_FILE=1024*1024

def _read_inventory(root,guard):
    root=Path(root).absolute()
    for path in (root,*root.parents):
        _checked(path,directory=True)
    before=_identity(_checked(root,directory=True))
    expected={f"{label}-{part}" for label in LABELS for part in NAMES}
    if {p.name for p in root.iterdir()}!=expected:
        raise ValueError("unexpected fixture root")
    out={}
    for folder in sorted(expected):
        part=folder.split("-")[1]
        d=root/folder
        old=_identity(_checked(d,directory=True))
        if {p.name for p in d.iterdir()}!=set(NAMES[part]):
            raise ValueError("unexpected fixture inventory")
        ids={}
        for name in NAMES[part]:
            guard()
            raw,ids[name]=_stable_read(d/name,MAX_FILE)
            out[f"{folder}/{name}"]=digest(raw)
        for name,ident in ids.items():
            guard()
            if _identity(_checked(d/name))!=ident:
                raise ValueError("fixture changed")
        if _identity(_checked(d,directory=True))!=old:
            raise ValueError("fixture directory changed")
    if _identity(_checked(root,directory=True))!=before:
        raise ValueError("fixture root changed")
    guard()
    return out

def prepare_offline(root):
    """Only for original deterministic synthetic input in isolated staging."""
    root=Path(root);root.mkdir(exist_ok=False)
    s,rs=fixture(lambda:None)
    for label in LABELS:
        j=root/(label+"-journal");a=root/(label+"-authority")
        j.mkdir();a.mkdir()
        kw=dict(run_sha256="b"*64,manifest_sha256=write_case(j,s,rs[:4])["manifest_sha256"],
                anchor=AggregateAnchor(4,digest(rs[3]),"c"*64))
        for n in (5,6):
            (j/f"chunk-{n:04}.json").write_bytes(rs[n-1])
            capture_pin(s,j,a,verified_count=n,verified_tip=digest(rs[n-1]),**kw)
    raw=encode(dict(schema=1,synthetic=True,source=s.identity,
                    inventory=_read_inventory(root,lambda:None)))
    return raw,digest(raw)

def run_prepared_pair(root,manifest_raw,expected_sha256,guard,*,order=(0,1),record=None):
    if tuple(sorted(order))!=(0,1) or len(order)!=2:
        raise ValueError("pair order")
    if len(manifest_raw)>16384 or digest(manifest_raw)!=expected_sha256:
        raise ValueError("fixture manifest pin")
    s,rs=fixture(guard)
    manifest=decode(manifest_raw)
    actual=encode(dict(schema=1,synthetic=True,source=s.identity,
                       inventory=_read_inventory(root,guard)))
    if actual!=manifest_raw or manifest["synthetic"] is not True:
        raise ValueError("fixture manifest mismatch")
    root=Path(root)
    arms={}
    for arm in order:
        label=LABELS[arm];j=root/(label+"-journal");a=root/(label+"-authority")
        kw=dict(run_sha256="b"*64,manifest_sha256=manifest["inventory"][label+"-journal/source-manifest-private.json"],
                anchor=AggregateAnchor(4,digest(rs[3]),"c"*64))
        guard()
        arms[label]=run_prepared_arm(s,rs,j,a,kw,arm,guard)
        if record is not None:record(label,arms[label])
    for key in ("pin","tip","summary"):
        if arms["baseline"][key]!=arms["candidate"][key]:
            raise ValueError("pair mismatch")
    return arms
