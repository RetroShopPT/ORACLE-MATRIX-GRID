"""Protect confirmed progress from an uncommitted in-memory shadow append.

Original synthetic fixture: seven durable chunks and a final candidate.
Neither the fixture nor the test makes any dataset-clearance assertion.
"""
from pathlib import Path
import tempfile
import unittest

from checkpoint_pins import AggregateAnchor, ObservedHead, capture_pin, recover_observed_pinned
from overlap_journal import verify_journal
from resumable_overlap import digest, encode
from test_multiple_anchor_suffixes import synthetic
from test_resume_directory import write_case


def exercise():
    snapshot, receipts, _ = synthetic()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        journal, authority = root/"journal", root/"authority"
        journal.mkdir()
        authority.mkdir()
        kw = dict(run_sha256="b"*64,
                  manifest_sha256=write_case(journal, snapshot, receipts[:4])["manifest_sha256"],
                  anchor=AggregateAnchor(4, digest(receipts[3]), "c"*64))
        for count in (5, 6, 7):
            with (journal/f"chunk-{count:04}.json").open("xb") as f:
                f.write(receipts[count-1])
            tip = digest(receipts[count-1])
            marker = capture_pin(snapshot, journal, authority, verified_count=count,
                                 verified_tip=tip, **kw)
        head = ObservedHead(7, tip, marker)
        def recover(observed):
            return recover_observed_pinned(snapshot, journal, authority,
                                           observed_head=observed, **kw)
        def inventory():
            return {str(p.relative_to(root)): p.read_bytes()
                    for p in root.rglob("*") if p.is_file()}
        prefix = recover(head)
        confirmed = prefix.summary()
        before = inventory()
        candidate = encode(snapshot.advance(prefix.previous, tip=prefix.tip, max_lines=12))
        assert candidate == receipts[7]
        next_tip = digest(candidate)
        expected = verify_journal(snapshot, receipts, next_tip)
        shadow = prefix.verifier.append(candidate, next_tip)
        assert shadow == expected
        # The time guard can now end the attempt before either file exists.
        # A summary reading must still describe the authenticated prefix.
        reported = prefix.summary()
        restart = recover(head)
        assert inventory() == before
        assert restart.summary() == confirmed and restart.tip == head.tip
        assert prefix.tip == head.tip and prefix.next_name == "chunk-0008.json"
        # Caller mutation of returned summary cannot alter confirmed state.
        mutated = prefix.summary()
        mutated["rows"] = -1
        immutable_summary = prefix.summary() == reported
        # A later independently requalified attempt publishes both files.
        new = encode(snapshot.advance(restart.previous, tip=restart.tip, max_lines=12))
        assert new == candidate
        assert restart.verifier.append(new, next_tip) == expected
        with (journal/restart.next_name).open("xb") as f:
            f.write(new)
        persisted = capture_pin(snapshot, journal, authority, verified_count=8,
                                verified_tip=next_tip, **kw)
        latest = recover(ObservedHead(8, next_tip, persisted))
        try:
            recover(head)
        except ValueError:
            old_head_rejected = True
        else:
            old_head_rejected = False
        assert all(inventory()[k] == v for k,v in before.items())
        return dict(confirmed=confirmed, provisional=shadow, reported=reported,
                    recovered=latest.summary(), old_head_rejected=old_head_rejected,
                    immutable_summary=immutable_summary)


class ObservedPrefixSnapshotTests(unittest.TestCase):
    def test_confirmed_summary_not_speculative(self):
        r = exercise()
        self.assertEqual(r["confirmed"]["rows"], 84)
        self.assertEqual(r["provisional"]["rows"], 96)
        self.assertTrue(r["provisional"]["complete"])
        self.assertEqual(r["reported"], r["confirmed"])
        self.assertFalse(r["reported"]["complete"])
        self.assertTrue(r["immutable_summary"])
        self.assertEqual(r["recovered"], r["provisional"])
        self.assertTrue(r["old_head_rejected"])


if __name__ == "__main__":
    unittest.main()
