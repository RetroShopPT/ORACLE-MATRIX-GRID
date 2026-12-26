"""New synthetic regressions; no actual training reports or model data."""
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench_hourly_membership import START, END, create_fixture, report, accuracy
from hourly_membership import ScanError, scan_hour
from hourly_reference import reference


class HourlyMembershipTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, value=None, *, mtime=START, raw=None):
        d = self.root / name
        d.mkdir()
        f = d / "report.json"
        if raw is None:
            raw = json.dumps(report(START.isoformat()) if value is None else value).encode()
        f.write_bytes(raw)
        os.utime(f, (mtime.timestamp(), mtime.timestamp()))
        return f

    def scan(self, **kw):
        return scan_hour(self.root, START, END, **kw)

    def test_normal_exact_projection_and_aggregates(self):
        expected = create_fixture(self.root, False)
        base = reference(self.root, START, END)
        candidate = self.scan()
        self.assertEqual(accuracy(base, expected), accuracy(candidate, expected))
        for key in ("windows", "domains", "scores"):
            self.assertEqual(base[key], candidate[key])
        self.assertEqual(sorted(base["reports"], key=lambda r: r["run"]),
                         sorted(candidate["reports"], key=lambda r: r["run"]))

    def test_restored_mtime_recovers_silent_omissions(self):
        expected = create_fixture(self.root, True)
        base, cand = reference(self.root, START, END), self.scan()
        self.assertEqual(accuracy(base, expected)["matched"], 16)
        self.assertEqual(accuracy(cand, expected)["matched"], 48)
        self.assertEqual(cand["windows"]["optimizer_updates"], 1920)
        self.assertEqual(cand["unfinished"], 4)
        self.assertEqual(cand["scanned_reports"], 512)

    def test_half_open_boundaries_and_offsets(self):
        values = [START.isoformat(), (START-dt.timedelta(microseconds=1)).isoformat(),
                  (END-dt.timedelta(microseconds=1)).isoformat(), END.isoformat(),
                  "2000-01-01T05:30:00-05:00", "2000-01-01T16:30:00+05:30"]
        for i, value in enumerate(values):
            self.write(str(i), report(value))
        self.assertEqual([r["run"] for r in self.scan()["reports"]], ["0", "4", "2"])

    def test_numeric_timestamp_submicrosecond_boundary(self):
        values = [START.timestamp(), math.nextafter(START.timestamp(), -math.inf),
                  math.nextafter(END.timestamp(), -math.inf), END.timestamp()]
        for i, value in enumerate(values):
            self.write(str(i), report(value))
        self.assertEqual({r["run"] for r in self.scan()["reports"]}, {"0", "2"})

    def test_equal_recorded_time_deterministic_order(self):
        self.write("z")
        self.write("a")
        self.assertEqual([r["run"] for r in self.scan()["reports"]], ["a", "z"])

    def test_identical_payload_distinct_runs_not_deduped(self):
        self.write("a")
        self.write("b")
        rows = self.scan()["reports"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["report_sha256"], rows[1]["report_sha256"])

    def test_read_only_identical_hash_and_mtime(self):
        f = self.write("a")
        raw, mtime = f.read_bytes(), f.stat().st_mtime_ns
        result = self.scan()
        self.assertEqual(result["reports"][0]["report_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual((f.read_bytes(), f.stat().st_mtime_ns), (raw, mtime))

    def test_unfinished_and_unrelated_visible(self):
        (self.root / "unfinished").mkdir()
        (self.root / "metadata.txt").write_text("synthetic")
        result = self.scan()
        self.assertTrue(result["scan_completed"])
        self.assertEqual(result["unfinished"], 1)
        self.assertEqual(result["entries"], 2)
        self.assertEqual(result["scanned_reports"], 0)

    def test_invalid_unknown_membership_aborts_even_old_mtime(self):
        self.write("valid")
        self.write("invalid", raw=b"{", mtime=START-dt.timedelta(days=1))
        with self.assertRaisesRegex(ScanError, "^invalid_report$"):
            self.scan()

    def test_naive_timestamp_rejected(self):
        self.write("a", report("2000-01-01T10:00:00"))
        with self.assertRaisesRegex(ScanError, "^invalid_report$"):
            self.scan()

    def test_boolean_timestamp_rejected(self):
        self.write("a", report(True))
        with self.assertRaisesRegex(ScanError, "^invalid_report$"):
            self.scan()

    def test_nonfinite_json_rejected(self):
        self.write("a", raw=b'{"observed_at":1e9999}')
        with self.assertRaisesRegex(ScanError, "^invalid_report$"):
            self.scan()

    def test_duplicate_key_rejected(self):
        self.write("a", raw=b'{"observed_at":946720800,"observed_at":946720801}')
        with self.assertRaisesRegex(ScanError, "^invalid_report$"):
            self.scan()

    def test_invalid_counts_no_partial_aggregate(self):
        bad = report(START.isoformat())
        bad["optimizer_updates"] = True
        self.write("a", bad)
        with self.assertRaisesRegex(ScanError, "^invalid_report$"):
            self.scan()

    def test_entry_budget_counts_non_run_entries(self):
        (self.root / "a").write_text("synthetic")
        self.write("b")
        with self.assertRaisesRegex(ScanError, "^entry_limit$"):
            self.scan(max_entries=1)

    def test_report_and_total_byte_budget(self):
        a = self.write("a")
        self.write("b")
        size = a.stat().st_size
        with self.assertRaisesRegex(ScanError, "^byte_limit$"):
            self.scan(max_report_bytes=size-1)
        with self.assertRaisesRegex(ScanError, "^byte_limit$"):
            self.scan(max_total_bytes=size)
        self.assertEqual(self.scan(max_total_bytes=2*size)["scanned_bytes"], 2*size)

    def test_report_directory_not_regular(self):
        p = self.root / "a" / "report.json"
        p.mkdir(parents=True)
        with self.assertRaisesRegex(ScanError, "^nonregular_report$"):
            self.scan()

    def test_symlink_entry_rejected(self):
        with tempfile.TemporaryDirectory() as external:
            try:
                (self.root / "link").symlink_to(external, target_is_directory=True)
            except OSError:
                self.skipTest("symlink not available")
            with self.assertRaisesRegex(ScanError, "^linked_entry$"):
                self.scan()

    def test_symlink_report_rejected(self):
        with tempfile.TemporaryDirectory() as external:
            external_file = Path(external) / "report.json"
            external_file.write_text("synthetic")
            d = self.root / "a"
            d.mkdir()
            try:
                (d / "report.json").symlink_to(external_file)
            except OSError:
                self.skipTest("symlink not available")
            with self.assertRaisesRegex(ScanError, "^nonregular_report$"):
                self.scan()

    def test_changed_report_during_read_rejected(self):
        f = self.write("a")
        original = os.fstat
        calls = 0

        def mutate_on_second(fd):
            nonlocal calls
            calls += 1
            if calls == 2:
                with f.open("ab") as writer:
                    writer.write(b" ")
            return original(fd)

        with patch("hourly_membership.os.fstat", side_effect=mutate_on_second):
            with self.assertRaisesRegex(ScanError, "^report_changed$"):
                self.scan()

    def test_root_entry_change_rejected(self):
        self.write("a")
        from hourly_membership import _read_report

        def mutate(*args):
            payload = _read_report(*args)
            (self.root / "created").mkdir(exist_ok=True)
            return payload

        with patch("hourly_membership._read_report", side_effect=mutate):
            with self.assertRaisesRegex(ScanError, "^directory_changed$"):
                self.scan()

    def test_wrong_hour_and_noninteger_limits_rejected(self):
        with self.assertRaises(ValueError):
            scan_hour(self.root, START, END+dt.timedelta(seconds=1))
        with self.assertRaises(ValueError):
            self.scan(max_entries=True)

    def test_missing_root_aborts(self):
        with self.assertRaisesRegex(ScanError, "^io_error$"):
            scan_hour(self.root / "missing", START, END)


if __name__ == "__main__":
    unittest.main()
