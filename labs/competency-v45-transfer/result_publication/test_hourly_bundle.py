"""No production state; real subprocess crashes, byte and mtime checks."""
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import hourly_bundle as b
from bench_bundle import HOUR, child, complete, fixture, initialize, paths, snapshot
from publish_once import encode


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        initialize(self.root)
        self.plan = fixture()
        self.targets = paths(self.root, self.plan)
        self.anchor = self.root / "hourly-publication-plans" / (HOUR + ".plan.json")

    def test_clean_and_idempotent(self):
        first = b.publish_bundle(self.root, self.plan)
        self.assertEqual(list(first.values())[1:], ["created"] * 4)
        before = snapshot(self.root, self.plan)
        second = b.resume_bundle(self.root, HOUR)
        self.assertEqual(list(second.values())[1:], ["adopted"] * 4)
        self.assertEqual(snapshot(self.root, self.plan), before)
        self.assertTrue(complete(self.root, self.plan))

    def test_abrupt_exit_each_boundary(self):
        for stop in (0, 1, 2, 3):
            with self.subTest(stop=stop), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                initialize(root)
                self.assertEqual(child(root, "candidate", stop).returncode, 73)
                before = snapshot(root, self.plan)
                self.assertEqual(len(before), stop)
                result = b.resume_bundle(root, HOUR)
                self.assertEqual(result["plan"], "adopted")
                self.assertTrue(complete(root, self.plan))
                after = snapshot(root, self.plan)
                self.assertTrue(all(after[k] == v for k, v in before.items()))

    def test_crash_inside_hard_link_publication(self):
        for stop in (0, 1, 2, 3):
            with self.subTest(stop=stop), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                initialize(root)
                self.assertEqual(child(root, "candidate-link", stop).returncode, 73)
                pending = list(root.rglob("*.pending"))
                self.assertEqual(len(pending), 1)
                before = pending[0].read_bytes()
                self.assertEqual(child(root, "resume").returncode, 0)
                self.assertTrue(complete(root, self.plan))
                # Never reuse, edit or remove the interrupted worker's alias.
                self.assertEqual(pending[0].read_bytes(), before)

    def test_crash_before_plan_link_no_final_names(self):
        self.assertEqual(child(self.root, "candidate-before-plan-link", 0).returncode, 73)
        self.assertFalse(self.anchor.exists())
        self.assertFalse(any(path.exists() for path in self.targets))
        self.assertNotEqual(child(self.root, "resume").returncode, 0)
        self.assertEqual(child(self.root, "candidate").returncode, 0)
        self.assertTrue(complete(self.root, self.plan))

    def test_baseline_partial_fails_closed(self):
        self.assertEqual(child(self.root, "baseline", 1).returncode, 73)
        before = snapshot(self.root, self.plan)
        self.assertNotEqual(child(self.root, "baseline").returncode, 0)
        self.assertEqual(snapshot(self.root, self.plan), before)
        self.assertFalse(complete(self.root, self.plan))

    def test_plan_conflict_after_interruption(self):
        self.assertEqual(child(self.root, "candidate", 1).returncode, 73)
        before = snapshot(self.root, self.plan)
        with self.assertRaises(b.Conflict):
            b.publish_bundle(self.root, fixture("y"))
        self.assertEqual(snapshot(self.root, self.plan), before)
        b.resume_bundle(self.root, HOUR)
        self.assertTrue(complete(self.root, self.plan))

    def test_legacy_orphan_even_exact_refused(self):
        self.targets[0].write_bytes(encode(self.plan["feedback"]))
        before = snapshot(self.root, self.plan)
        with self.assertRaises(b.Conflict):
            b.publish_bundle(self.root, self.plan)
        self.assertFalse(self.anchor.exists())
        self.assertEqual(snapshot(self.root, self.plan), before)

    def test_existing_later_conflict_blocks_earlier_writes(self):
        self.assertEqual(child(self.root, "candidate", 0).returncode, 73)
        self.targets[1].write_bytes(b"corrupt")
        with self.assertRaises(b.Conflict):
            b.resume_bundle(self.root, HOUR)
        self.assertFalse(self.targets[0].exists())
        self.assertEqual(self.targets[1].read_bytes(), b"corrupt")
        self.assertFalse(self.targets[2].exists())

    def test_exact_json_value_not_same_bytes(self):
        self.assertEqual(child(self.root, "candidate", 1).returncode, 73)
        altered = encode(self.plan["feedback"]).rstrip()
        self.targets[0].write_bytes(altered)
        with self.assertRaises(b.Conflict):
            b.resume_bundle(self.root, HOUR)
        self.assertEqual(self.targets[0].read_bytes(), altered)
        self.assertFalse(self.targets[1].exists())

    def test_no_anchor_resume(self):
        with self.assertRaises(b.Conflict):
            b.resume_bundle(self.root, HOUR)

    def test_invalid_plan_before_writes(self):
        mutations = (
            lambda p: p.update(feedback_name="../escape-feedback.json"),
            lambda p: p.update(audit_name="audit-supervision-evil:stream.json"),
            lambda p: p.update(hour="2024-02-31T03"),
            lambda p: p["audit"]["oracle_feedback"].update(sha256="0" * 64),
            lambda p: p["hour_record"].update(source_audit_sha256="0" * 64),
            lambda p: p["hour_record"].update(period_end_utc="2024-01-02T05:00:00+00:00"),
            lambda p: p["hour_record"].update(period_start_utc="2024-01-02T04:00:00+01:00"),
            lambda p: p.update(schema=True),
            lambda p: p.update(unknown="unexpected"),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                plan = copy.deepcopy(self.plan)
                mutate(plan)
                with self.assertRaises(ValueError):
                    b.publish_bundle(self.root, plan)
                self.assertFalse(self.anchor.exists())
                self.assertFalse(any(p.exists() for p in self.targets))

    def test_budget(self):
        with patch.object(b, "ARTIFACT_LIMIT", 1024):
            with self.assertRaises(ValueError):
                b.publish_bundle(self.root, self.plan)
        self.assertFalse(self.anchor.exists())

    def test_malformed_anchor(self):
        self.anchor.write_bytes(b'{"schema":1')
        with self.assertRaises(ValueError):
            b.resume_bundle(self.root, HOUR)
        self.assertFalse(any(p.exists() for p in self.targets))

    def test_wrong_hour_anchor(self):
        plan = copy.deepcopy(self.plan)
        plan["hour"] = "2024-01-02T04"
        plan["hour_record"]["period_start_utc"] = "2024-01-02T04:00:00+00:00"
        plan["hour_record"]["period_end_utc"] = "2024-01-02T05:00:00+00:00"
        self.anchor.write_bytes(encode(plan))
        with self.assertRaises(b.Conflict):
            b.resume_bundle(self.root, HOUR)
        self.assertFalse(any(p.exists() for p in self.targets))

    def test_symlink_not_adopted(self):
        other = self.root / "other.json"
        other.write_bytes(encode(self.plan["feedback"]))
        try:
            self.targets[0].symlink_to(other)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(b.Conflict):
            b.publish_bundle(self.root, self.plan)
        self.assertTrue(self.targets[0].is_symlink())
        self.assertFalse(self.anchor.exists())

    def test_race_same_plan_and_conflicting_plan(self):
        worker = str(Path(__file__).with_name("bench_bundle.py"))
        for variants in (("x", "x"), ("x", "y")):
            with self.subTest(variants=variants), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                initialize(root)
                procs = [subprocess.Popen([sys.executable, worker, "--child", tmp,
                                           "candidate", "-1", v],
                                          stdout=subprocess.DEVNULL,
                                          stderr=subprocess.DEVNULL) for v in variants]
                codes = [p.wait(timeout=30) for p in procs]
                self.assertEqual(codes.count(0), 2 if variants[0] == variants[1] else 1)
                winner = fixture(variants[codes.index(0)])
                self.assertTrue(complete(root, winner))
                self.assertEqual(b.resume_bundle(root, HOUR)["plan_sha256"], b.digest(winner))


if __name__ == "__main__":
    unittest.main()
