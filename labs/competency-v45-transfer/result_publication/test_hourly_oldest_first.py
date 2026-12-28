"""Independent regression assertions for the oldest-first hypothesis."""
import json
from pathlib import Path
import tempfile
import unittest

from bench_hourly_batch import HOURS
from bench_hourly_membership import report
from bench_hourly_oldest_first import trial, OPTIONS
from hourly_batch_membership import scan_hours
from hourly_membership import ScanError


class OldestFirstTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for i in range(12):
            d = self.root / str(i)
            d.mkdir()
            (d / "report.json").write_text(json.dumps(report(HOURS[i % 4].isoformat(), i)))

    def test_exact_results_and_full_read_amplification(self):
        baseline, bm = trial(self.root, HOURS[:4], oldest_first=False)
        candidate, cm = trial(self.root, HOURS[:4], oldest_first=True)
        self.assertEqual(candidate, baseline)
        self.assertEqual((bm["first_reads"], bm["all_reads"]), (12, 12))
        self.assertEqual((cm["first_reads"], cm["all_reads"]), (12, 48))
        self.assertEqual([x["windows"]["reports"] for x in candidate.values()], [3]*4)

    def test_one_hour_reads_nonselected_reports(self):
        oldest, m = trial(self.root, HOURS[:1], oldest_first=True)
        self.assertEqual(m["first_reads"], 12)
        self.assertEqual(len(oldest[HOURS[0]]["reports"]), 3)

    def test_malformed_nonselected_json_aborts_even_single_hour(self):
        (self.root / "3/report.json").write_text("bad JSON")
        for starts in (HOURS[:1], HOURS[:4]):
            with self.assertRaisesRegex(ScanError, "^invalid_report$"):
                scan_hours(self.root, starts, **OPTIONS)

    def test_timestamp_outside_target_must_still_be_valid(self):
        (self.root / "3/report.json").write_text(json.dumps(report("not-a-date", 3)))
        for starts in (HOURS[:1], HOURS[:4]):
            with self.assertRaisesRegex(ScanError, "^invalid_report$"):
                scan_hours(self.root, starts, **OPTIONS)

    def test_subset_does_not_certify_later_hour_semantic_fields(self):
        bad = report(HOURS[3].isoformat(), 3)
        bad["optimizer_updates"] = -1
        (self.root / "3/report.json").write_text(json.dumps(bad))
        subset = scan_hours(self.root, HOURS[:1], **OPTIONS)
        self.assertEqual(set(subset), {HOURS[0]})
        with self.assertRaisesRegex(ScanError, "^invalid_report$"):
            scan_hours(self.root, HOURS[:4], **OPTIONS)

    def test_unchanged_sources_and_empty_requested_hour(self):
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.glob("*/report.json")}
        a, _ = trial(self.root, HOURS[:6], oldest_first=False)
        b, _ = trial(self.root, HOURS[:6], oldest_first=True)
        self.assertEqual(a, b)
        self.assertEqual(b[HOURS[5]]["windows"]["reports"], 0)
        self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before})


if __name__ == "__main__":
    unittest.main()
