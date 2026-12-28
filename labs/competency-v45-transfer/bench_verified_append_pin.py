"""Synthetic full recovery/append/pin/fresh recovery comparison."""
import json
import platform
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch
from checkpoint_pins import AggregateAnchor, recover_pinned, capture_pin
from resumable_overlap import Snapshot, encode, digest, decode
from overlap_journal import verify_journal
from result_publication.publish_once import publish_json_once
from test_resume_directory import write_case
from verified_append_pin import append_and_capture
from paired_run import percentile
from baseline_readback import qualify_directory as baseline_qualify

def fixture():
    # Synthetic 6 full chunks + 1 shorter chunk. Mixed blank/nonblank
    # rows and some exact/numeric overlap; never a model holdout.
    c=[("0","ADD.W D0=1234 D1=5678; C?",1234,5678)]
    raw=(b'{"prompt":"ADD.W D0=1234 D1=5678; C?"}\n\n'*12800)+b'\n'
    s=Snapshot(raw,1,"a"*64,c)
    rs=[];p=None;t=None
    for limit in [4096]*6+[1024]:
        p=encode(s.advance(p,tip=t,max_lines=limit));t=digest(p);rs.append(p)
    return s,tuple(rs)

def run(rounds=21):
    s,rs=fixture()
    times=[[],[]];guards=[[],[]];pin_hashes=set()
    # Both arms build the same starting directory, including two external
    # pins, outside timing. Both measure the entire same runtime path.
    for i in range(rounds):
        for arm in ((0,1) if i%2==0 else (1,0)):
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp).resolve();j=root/"j";a=root/"a";j.mkdir();a.mkdir()
                kw=dict(run_sha256="b"*64,manifest_sha256=write_case(j,s,rs[:4])["manifest_sha256"],
                    anchor=AggregateAnchor(4,digest(rs[3]),"c"*64))
                for n in (5,6):
                    (j/f"chunk-{n:04}.json").write_bytes(rs[n-1])
                    capture_pin(s,j,a,verified_count=n,verified_tip=digest(rs[n-1]),**kw)
                calls=0
                def guard():
                    nonlocal calls
                    calls+=1
                    # A cheap real filesystem guard; no artificial delays.
                    if any((root/f"PAUSE-{k}").exists() for k in range(6)):
                        raise RuntimeError("pause")
                if arm==0:
                    with patch("checkpoint_pins.qualify_directory",baseline_qualify):
                        t=perf_counter();p=recover_pinned(s,j,a,guard=guard,**kw)
                        summary=verify_journal(s,rs,digest(rs[-1]),guard=guard)
                        assert p.verifier.append(rs[-1],digest(rs[-1]),guard=guard)==summary
                        guard();q=publish_json_once(j/"chunk-0007.json",decode(rs[-1]))
                        assert q["sha256"]==digest(rs[-1])
                        pin=capture_pin(s,j,a,verified_count=7,verified_tip=digest(rs[-1]),guard=guard,**kw)
                        final=recover_pinned(s,j,a,guard=guard,**kw)
                        elapsed=perf_counter()-t
                else:
                    t=perf_counter();p=recover_pinned(s,j,a,guard=guard,**kw)
                    summary=p.verifier.append(rs[-1],digest(rs[-1]),guard=guard)
                    summary,pin=append_and_capture(s,j,a,previous_receipts=rs[:-1],receipt=rs[-1],
                        incremental_summary=summary,guard=guard,**kw)
                    final=recover_pinned(s,j,a,guard=guard,**kw)
                    elapsed=perf_counter()-t
                assert final.summary()==summary and final.tip==digest(rs[-1])
                assert final.summary()==verify_journal(s,rs,digest(rs[-1]))
                pin_hashes.add(pin);times[arm].append(elapsed*1000);guards[arm].append(calls)
    assert len(pin_hashes)==1
    return dict(rounds_per_arm=rounds,source_lines=len(s.lines),source_bytes=s.identity["source_bytes"],
        baseline=dict(p50_ms=median(times[0]),p95_ms=percentile(times[0],.95),guard_calls=sorted(set(guards[0]))),
        candidate=dict(p50_ms=median(times[1]),p95_ms=percentile(times[1],.95),guard_calls=sorted(set(guards[1]))),
        identical_pin=True,identical_fresh_recovery=True,python=platform.python_version(),machine=platform.machine(),
        measured_scope="synthetic isolated same path with real pause-file checks; no Windows/GRID/Morpheus inference",
        model_evaluated=False,training=False,clearance=False)

if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
