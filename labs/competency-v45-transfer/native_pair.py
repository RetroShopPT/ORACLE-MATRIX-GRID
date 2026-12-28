"""Bounded same-path native synthetic paired pilot; injected existing guard.

No production data, leases or policy owned by this module. Caller must hold
existing leases for the entire invocation and supply the real guard.
"""
import platform
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from checkpoint_pins import AggregateAnchor, recover_pinned, capture_pin
from resumable_overlap import Snapshot, encode, digest, decode
from overlap_journal import verify_journal
from result_publication.publish_once import publish_json_once
from test_resume_directory import write_case
from verified_append_pin import append_and_capture
from baseline_readback import qualify_directory as baseline_qualify

def fixture(guard):
    c=[("0","ADD.W D0=1234 D1=5678; C?",1234,5678)]
    raw=(b'{"prompt":"ADD.W D0=1234 D1=5678; C?"}\n\n'*800)+b'\n'
    s=Snapshot(raw,1,"a"*64,c)
    rs=[];p=None;t=None
    for limit in [256]*6+[64]:
        guard();p=encode(s.advance(p,tip=t,max_lines=limit,guard=guard));t=digest(p);rs.append(p)
    return s,tuple(rs)

def run_pair(root, guard, *, order=(0,1), record=None):
    """Report each completed arm; pair only valid after identical readback."""
    root=Path(root);root.mkdir(exist_ok=False)
    s,rs=fixture(guard)
    arms={}
    for arm in order:
        label=("baseline","candidate")[arm]
        guard()
        j=root/(label+"-journal");a=root/(label+"-authority");j.mkdir();a.mkdir()
        kw=dict(run_sha256="b"*64,manifest_sha256=write_case(j,s,rs[:4])["manifest_sha256"],
            anchor=AggregateAnchor(4,digest(rs[3]),"c"*64))
        # Equal starting fixture, initial pins verified outside timer.
        for n in (5,6):
            guard();(j/f"chunk-{n:04}.json").write_bytes(rs[n-1])
            capture_pin(s,j,a,verified_count=n,verified_tip=digest(rs[n-1]),guard=guard,**kw)
        arms[label]=run_prepared_arm(s,rs,j,a,kw,arm,guard)
        if record is not None:record(label,arms[label])
    assert arms["baseline"]["summary"]==arms["candidate"]["summary"]
    assert arms["baseline"]["pin"]==arms["candidate"]["pin"]
    assert arms["baseline"]["tip"]==arms["candidate"]["tip"]
    return dict(order=list(order),source_lines=len(s.lines),source_bytes=s.identity["source_bytes"],
        baseline=arms["baseline"],candidate=arms["candidate"],identical_pin=True,identical_fresh_recovery=True,
        python=platform.python_version(),machine=platform.machine(),system=platform.system(),
        synthetic=True,training=False,clearance=False)

def run_prepared_arm(s,rs,j,a,kw,arm,guard):
    """Full paired measurement; caller verifies trusted preparation and leases."""
    calls=0
    def bounded():
        nonlocal calls
        calls+=1
        guard()
    guard();t=perf_counter()
    if arm==0:
        with patch("checkpoint_pins.qualify_directory",baseline_qualify):
            p=recover_pinned(s,j,a,guard=bounded,**kw)
            summary=verify_journal(s,rs,digest(rs[-1]),guard=bounded)
            assert p.verifier.append(rs[-1],digest(rs[-1]),guard=bounded)==summary
            bounded();q=publish_json_once(j/"chunk-0007.json",decode(rs[-1]))
            assert q["sha256"]==digest(rs[-1])
            pin=capture_pin(s,j,a,verified_count=7,verified_tip=digest(rs[-1]),guard=bounded,**kw)
            final=recover_pinned(s,j,a,guard=bounded,**kw)
    else:
        p=recover_pinned(s,j,a,guard=bounded,**kw)
        summary=p.verifier.append(rs[-1],digest(rs[-1]),guard=bounded)
        summary,pin=append_and_capture(s,j,a,previous_receipts=rs[:-1],receipt=rs[-1],
            incremental_summary=summary,guard=bounded,**kw)
        final=recover_pinned(s,j,a,guard=bounded,**kw)
    elapsed=perf_counter()-t
    assert final.summary()==summary and final.tip==digest(rs[-1])
    assert final.summary()==verify_journal(s,rs,digest(rs[-1]),guard=guard)
    return dict(wall_ms=elapsed*1000,guard_calls=calls,pin=pin,tip=final.tip,summary=summary)
