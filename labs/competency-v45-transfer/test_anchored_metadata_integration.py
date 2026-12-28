"""Cross-layer QA for an aggregate-anchor extension under divergent stat views.

All fixtures are original synthetic records. The Windows metadata discrepancy
is injected into the real file/receipt protocol; this is not native NTFS,
a power-loss test, a corpus clearance or an inference benchmark.
"""
from collections import Counter
from contextlib import contextmanager, ExitStack
from pathlib import Path
from types import SimpleNamespace
import os
import tempfile
import unittest
from unittest.mock import patch

import resume_directory as rd
from checkpoint_pins import AggregateAnchor, capture_pin, recover_pinned
from overlap_journal import verify_journal
from resumable_overlap import Snapshot, decode, digest, encode
from result_publication.publish_once import publish_json_once
from test_resume_directory import write_case


def fixture():
    # Three disjoint batches; exactly one intentionally matching pair per
    # batch. Independent expected collision counts are specified below.
    candidates = [(f"synthetic-{i}", f"Original test pair {i}", 4000+i, 30000+i)
                  for i in range(12)]
    rows = [{"operands": [1000+i, 50000+i]} for i in range(96)]
    for k in range(3):
        rows[32*k+17] = {"operands": [0x10000+30000+k, 0x20000+4000+k]}
    raw = b"".join(encode(r) for r in rows)
    snapshot = Snapshot(raw, 1, "b"*64, candidates)
    receipts = []
    for _ in range(3):
        prev = receipts[-1] if receipts else None
        receipts.append(encode(snapshot.advance(prev, tip=digest(prev) if prev else None,
                                                max_lines=32)))
    return snapshot, receipts


def inventory(root):
    return {str(p.relative_to(root)): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


@contextmanager
def stat_views(root, *, strict=False, fault=None, target=None, normal=False):
    """Simulate stable per-handle ctime, or a mutation on one handle.

    strict=True is the previous cross-view equality policy. The other
    checks and the actual journal and pin I/O are identical in both arms.
    """
    actual_fstat, match = os.fstat, rd._same_open_file
    seen = Counter()
    inode = target.stat().st_ino if target is not None else None
    def fstat(fd):
        st = actual_fstat(fd)
        seen[st.st_ino] += 1
        ns = SimpleNamespace(**dict(zip(
            ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"),
            rd._identity(st))))
        # Synthesize the path/handle relation explicitly, independent of
        # the underlying test filesystem. The shared fields remain real.
        for path in root.rglob("*"):
            if path.is_file() and path.stat().st_ino == st.st_ino:
                ns.st_ctime_ns = path.stat().st_ctime_ns
                break
        if not normal:
            ns.st_ctime_ns += 123456789
        if st.st_ino == inode:
            if fault == "changing_ctime" and seen[inode] == 2:
                ns.st_ctime_ns += 1
            if fault == "wrong_inode":
                ns.st_ino += 1
        return ns
    with ExitStack() as stack:
        stack.enter_context(patch.object(os, "fstat", side_effect=fstat))
        stack.enter_context(patch.object(rd, "_same_open_file",
            side_effect=lambda a,b,**kw: match(a,b,windows=not strict and not normal)))
        yield seen


SCENARIOS = {
    "extend": (True, None),
    "restart_pinned": (True, None),
    "normal_control": (True, None),
    "orphan": (False, "suffix"),
    "journal_ctime_mutates": (False, "file changed"),
    "authority_ctime_mutates": (False, "file changed"),
    "wrong_inode": (False, "file changed"),
    "corrupt_chunk": (False, "journal"),
    "wrong_anchor": (False, "authority record"),
    "pin_capture_fault": (False, "file changed"),
}


def exercise(case, *, strict=False):
    """Return classification and verify side effects, without private data."""
    snap, receipts = fixture()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        journal, auth = root/"journal", root/"authority"
        journal.mkdir(); auth.mkdir()
        pins = write_case(journal, snap, receipts[:2])
        anchor = AggregateAnchor(2, digest(receipts[1]), "a"*64)
        kw = dict(run_sha256="b"*64, manifest_sha256=pins["manifest_sha256"],
                  anchor=anchor)
        chunk3, pin3 = journal/"chunk-0003.json", auth/"pin-0003.json"
        if case in {"restart_pinned", "authority_ctime_mutates", "wrong_anchor", "orphan", "pin_capture_fault"}:
            rr=publish_json_once(chunk3, decode(receipts[2]))
            assert rr["sha256"] == digest(receipts[2])
            if case not in {"orphan","pin_capture_fault"}:
                # Prepare a valid pre-existing pin with real metadata.
                capture_pin(snap,journal,auth,verified_count=3,
                            verified_tip=digest(receipts[2]),**kw)
        if case == "wrong_anchor":
            kw["anchor"] = AggregateAnchor(2, anchor.tip, "f"*64)
        if case == "corrupt_chunk":
            f=journal/"chunk-0001.json"
            f.write_bytes(f.read_bytes()+b" ")
        target, fault = None,None
        if case in {"journal_ctime_mutates", "wrong_inode"}:
            target=journal/"chunk-0001.json"
            fault="changing_ctime" if case=="journal_ctime_mutates" else "wrong_inode"
        elif case=="pin_capture_fault":
            target,fault=chunk3,"changing_ctime"
        elif case=="authority_ctime_mutates":
            target,fault=pin3,"changing_ctime"
        before=inventory(root)
        reason=None
        with stat_views(root, strict=strict, fault=fault, target=target,
                        normal=case=="normal_control") as calls:
            try:
                if case=="pin_capture_fault":
                    capture_pin(snap,journal,auth,verified_count=3,
                                verified_tip=digest(receipts[2]),**kw)
                prefix=recover_pinned(snap,journal,auth,**kw)
                if case in {"extend","normal_control"}:
                    assert prefix.summary()==verify_journal(snap,receipts[:2],anchor.tip)
                    assert prefix.summary()["rows"]==64
                    assert prefix.summary()["combined_rejected"]==2
                    assert prefix.next_name=="chunk-0003.json"
                    raw=encode(snap.advance(prefix.previous,tip=prefix.tip,max_lines=32))
                    assert raw==receipts[2]
                    expected=verify_journal(snap,receipts,digest(raw))
                    assert prefix.verifier.append(raw,digest(raw))==expected
                    assert publish_json_once(chunk3,decode(raw))["sha256"]==digest(raw)
                    pin=capture_pin(snap,journal,auth,verified_count=3,
                                    verified_tip=digest(raw),**kw)
                    assert digest(pin3.read_bytes())==pin
                    assert decode(pin3.read_bytes())["previous_pin_sha256"]==anchor.receipt_sha256
                    prefix=recover_pinned(snap,journal,auth,**kw)
                if case in {"extend","normal_control","restart_pinned"}:
                    assert prefix.summary()==verify_journal(snap,receipts,digest(receipts[2]))
                    assert prefix.summary()["rows"]==96
                    assert prefix.summary()["combined_rejected"]==3
                    assert prefix.summary()["complete"] and not prefix.summary()["clearance"]
                    assert prefix.next_name is None and prefix.tip==digest(receipts[2])
                    assert set(p.name for p in auth.iterdir())=={"pin-0003.json"}
            except ValueError as ex:
                reason=str(ex)
        after=inventory(root)
        if case=="pin_capture_fault":
            assert not list(auth.iterdir())
            try:
                recover_pinned(snap,journal,auth,**kw)
            except ValueError as ex:
                assert "suffix" in str(ex)
            else:
                raise AssertionError("orphan was adopted")
        # No original byte may be changed, even for the invalid cases.
        assert all(after.get(name)==raw for name,raw in before.items())
        if reason is not None:
            assert before==after
        if target is not None and not strict and case!="wrong_inode":
            assert calls[target.stat().st_ino]>=2
        if reason is None and case in {"extend","normal_control"}:
            assert set(after)-set(before)=={"journal/chunk-0003.json","authority/pin-0003.json"}
        elif reason is None:
            assert before==after
        return reason is None, reason


class AnchoredMetadataIntegration(unittest.TestCase):
    def test_candidate_classification_and_readback(self):
        for case,(allowed,reason) in SCENARIOS.items():
            with self.subTest(case=case):
                ok,actual=exercise(case)
                self.assertEqual(ok,allowed)
                if not allowed:self.assertIn(reason,actual)

    def test_previous_policy_comparison(self):
        expected={case: allowed for case,(allowed,_) in SCENARIOS.items()}
        baseline={case:exercise(case,strict=True)[0] for case in SCENARIOS}
        self.assertEqual({k for k in SCENARIOS if baseline[k]!=expected[k]},
                         {"extend","restart_pinned"})


if __name__=="__main__":
    unittest.main()
