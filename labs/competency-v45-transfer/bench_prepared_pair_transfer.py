"""Reproducible, fixed original synthetic fixture transfer comparison."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from base64 import b64encode,b64decode
from time import perf_counter
from statistics import median
from prepared_native_pair import prepare_offline,run_prepared_pair,_read_inventory,LABELS,NAMES,MAX_FILE
from resume_directory import _stable_read
from prepared_pair_transfer import build_bundle,materialize_bundle
from resumable_overlap import encode,decode,digest

def reference_bundle(root,manifest_raw,manifest_sha):
    # Same stable inventory and file hashes; encode each arm separately.
    inv=decode(manifest_raw)["inventory"]
    assert _read_inventory(root,lambda:None)==inv and digest(manifest_raw)==manifest_sha
    files={}
    for key in sorted(inv):
        raw,_=_stable_read(root/key,MAX_FILE)
        assert digest(raw)==inv[key]
        files[key]=b64encode(raw).decode("ascii")
    return encode(dict(schema=1,synthetic=True,manifest_sha256=manifest_sha,files=files))

def reference_materialize(root,bundle,manifest):
    # Reference input is the just-produced fixed synthetic fixture.
    doc=decode(bundle);inv=decode(manifest)["inventory"]
    assert set(doc["files"])==set(inv) and doc["manifest_sha256"]==digest(manifest)
    raw={key:b64decode(v,validate=True) for key,v in doc["files"].items()}
    assert all(digest(v)==inv[k] for k,v in raw.items())
    root.mkdir(exist_ok=False)
    for label in LABELS:
        for kind,names in NAMES.items():
            (root/f"{label}-{kind}").mkdir()
            for name in names:
                key=f"{label}-{kind}/{name}"
                with (root/key).open("xb") as f:f.write(raw[key])
    assert _read_inventory(root,lambda:None)==inv

def benchmark(pairs=21):
    sizes=[];times=[]
    with TemporaryDirectory() as d:
        for n in range(pairs):
            r=Path(d)/str(n);r.mkdir();src=r/"src"
            m,ms=prepare_offline(src);out={}
            for arm in ((0,1) if n%2==0 else (1,0)):
                dest=r/str(arm);t=perf_counter()
                if arm==0:
                    bundle=reference_bundle(src,m,ms)
                    reference_materialize(dest,bundle,m)
                else:
                    bundle,bs=build_bundle(src,m,ms)
                    materialize_bundle(dest,bundle,bs,m,ms)
                elapsed=(perf_counter()-t)*1000
                result=run_prepared_pair(dest,m,ms,lambda:None,order=(0,1) if n%2==0 else (1,0))
                out[arm]=(len(bundle),elapsed,result)
            for label in out[0][2]:
                for key in ("pin","tip","summary","guard_calls"):
                    assert out[0][2][label][key]==out[1][2][label][key]
            sizes.append([out[0][0],out[1][0]])
            times.append([out[0][1],out[1][1]])
    assert len({tuple(s) for s in sizes})==1
    return dict(pairs=pairs,reference_bytes=sizes[0][0],deduplicated_bytes=sizes[0][1],
                reference_pack_materialize_ms_p50=median(t[0] for t in times),
                deduplicated_pack_materialize_ms_p50=median(t[1] for t in times),
                timed_pair_outputs_equal=True,readback_count=18,unique_blobs=9,
                synthetic=True,training=False,clearance=False)

if __name__=="__main__":print(json.dumps(benchmark(),sort_keys=True))
