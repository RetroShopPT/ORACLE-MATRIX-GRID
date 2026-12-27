"""Cooperative cancellation on original synthetic hourly reports."""
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench_hourly_batch import HOURS, ONE_HOUR
import hourly_membership as single
import hourly_batch_membership as batch


class GuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        from bench_hourly_membership import report
        for i in range(12):
            p = self.root / str(i)
            p.mkdir()
            (p / "report.json").write_text(json.dumps(report(
                HOURS[i % 3].isoformat(), i)))

    def arms(self):
        return [(single, lambda **kw: single.scan_hour(
                    self.root, HOURS[0], HOURS[0] + ONE_HOUR, **kw)),
                (single, lambda **kw: batch.scan_hours(
                    self.root, HOURS[:1], **kw)),
                (batch, lambda **kw: batch.scan_hours(
                    self.root, HOURS[:3], **kw))]

    def test_refusal_after_third_read_aborts_all_paths(self):
        for module, call in self.arms():
            with self.subTest(module=module.__name__):
                reads = 0
                real = module._read_report
                def read(*args):
                    nonlocal reads
                    raw = real(*args)
                    reads += 1
                    return raw
                def guard():
                    if reads >= 3:
                        raise RuntimeError("private reason")
                with patch.object(module, "_read_report", side_effect=read):
                    with self.assertRaisesRegex(single.ScanError, "^guard_stopped$"):
                        call(guard=guard)
                self.assertEqual(reads, 3)

    def test_guard_during_initial_enumeration_prevents_report_reads(self):
        for module, call in self.arms():
            count = 0
            def guard():
                nonlocal count
                count += 1
                if count == 4:
                    raise OSError("private reason")
            with patch.object(module, "_read_report") as read:
                with self.assertRaisesRegex(single.ScanError, "^guard_stopped$"):
                    call(guard=guard)
                read.assert_not_called()

    def test_guard_after_all_reads_before_return(self):
        for module, call in self.arms():
            seen = 0
            def guard():
                nonlocal seen
                seen += 1
            kwargs = dict(include_score_coverage=True, include_payload_repetition=True)
            unguarded = call(**kwargs)
            self.assertEqual(call(guard=guard, **kwargs), unguarded)
            last_check = seen
            seen = 0
            def refuse_at_final():
                nonlocal seen
                seen += 1
                if seen == last_check:
                    raise ValueError("private reason")
            with self.assertRaisesRegex(single.ScanError, "^guard_stopped$"):
                call(guard=refuse_at_final, **kwargs)

    def test_invalid_guard_rejected_before_io(self):
        for module, call in self.arms():
            with patch.object(module, "_read_report") as read:
                with self.assertRaisesRegex(ValueError, "callable guard"):
                    call(guard=False)
                read.assert_not_called()

    def test_existing_faults_still_sanitized(self):
        (self.root / "1/report.json").write_text("not JSON")
        for _, call in self.arms():
            with self.assertRaisesRegex(single.ScanError, "^invalid_report$"):
                call(guard=lambda: None)

    def test_unchanged_files_on_abort(self):
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns)
                  for p in self.root.glob("*/report.json")}
        def stop():
            raise RuntimeError("pause")
        for _, call in self.arms():
            with self.assertRaises(single.ScanError):
                call(guard=stop)
        self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns)
                                 for p in before})


if __name__ == "__main__":
    unittest.main()
