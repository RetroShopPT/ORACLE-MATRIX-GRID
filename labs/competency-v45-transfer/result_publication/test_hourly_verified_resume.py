import tempfile
import unittest
from pathlib import Path

from bench_hourly_verified_resume import compare
from hourly_batch_replay import Conflict
from hourly_verified_resume import verified_resume
from hourly_pending_prefix import PendingEvidenceError
from publish_once import publish_json_once
from test_hourly_batch_replay import fixture, START, ONE, digest


class Recovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "lab"
        self.path, plan, prior, self.entries, _ = fixture(self.root)
        self.hours = [(START + i*ONE).strftime("%Y-%m-%dT%H") for i in range(89)]
        self.kw = dict(expected_prior_sha256=prior, expected_plan_sha256=digest(plan),
                       receipt_claims={}, guard=lambda: None)

    def resume(self, **kw):
        return verified_resume(self.root, self.path, self.hours, **(self.kw | kw))

    def test_masks(self):
        result = compare()
        self.assertEqual(result["inspect_batch_prefix"]["correct"], 235)
        self.assertEqual(result["verified_resume"], dict(correct=256, unsafe=0,
                                                         rejected=0, writes_on_invalid=0))

    def test_partial_and_repeat(self):
        for p, obj in self.entries[:3]:
            publish_json_once(p, obj)
        r = self.resume()
        self.assertEqual(r["pending_hours"], self.hours[4:])
        self.assertEqual(r["replay"]["prefix_adopted"], 3)
        snapshot = [(p.read_bytes(), p.stat().st_mtime_ns) for p, _ in self.entries]
        again = self.resume(receipt_claims=r["published_hashes"])
        self.assertEqual(again["replay"]["prefix_adopted"], 6)
        self.assertEqual(snapshot, [(p.read_bytes(), p.stat().st_mtime_ns) for p, _ in self.entries])

    def test_interrupt_resume(self):
        def stop():
            if self.entries[2][0].exists():
                raise RuntimeError("pause")
        with self.assertRaises(Conflict):
            self.resume(guard=stop)
        self.assertFalse(self.entries[3][0].exists())
        self.assertEqual(self.resume()["replay"]["prefix_adopted"], 3)

    def test_late_orphan(self):
        tail = self.root / "hourly-comparison" / (self.hours[-1]+".json")
        def drift():
            if self.entries[-1][0].exists() and not tail.exists():
                tail.mkdir()
        with self.assertRaisesRegex(Conflict, "unplanned_hour_present"):
            self.resume(guard=drift)

    def test_conflict_no_write(self):
        with self.assertRaises(PendingEvidenceError):
            self.resume(receipt_claims={self.hours[0]: "1"*64})
        with self.assertRaises(Conflict):
            self.resume(expected_plan_sha256="1"*64)
        with self.assertRaises(ValueError):
            self.resume(guard=None)
        self.assertFalse(self.entries[0][0].exists())
