"""Synthetic coverage tests; no model evaluation or production reports."""
import json
from pathlib import Path
import tempfile
import unittest

from bench_hourly_batch import HOURS, ONE_HOUR
from bench_hourly_membership import report
from bench_score_coverage import witness
import hourly_membership as member
import hourly_batch_membership as batch


class CoverageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, groups, hour=0):
        obj = report(HOURS[hour].isoformat())
        if groups is None:
            del obj["scores"]
        else:
            obj["scores"] = groups
        path = self.root/name/"report.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(obj))
        return path

    def scan(self, **kw):
        return member.scan_hour(self.root,HOURS[0],HOURS[0]+ONE_HOUR,**kw)

    def test_equal_legacy_sums_different_joint_coverage(self):
        self.write("a",{"test":{"total":10,"baseline":3,"candidate":4,"regressions":1}})
        self.write("b",{"test":{}})
        first = self.scan(include_score_coverage=True)
        self.write("a",{"test":{"total":10,"baseline":3}})
        self.write("b",{"test":{"candidate":4,"regressions":1}})
        second = self.scan(include_score_coverage=True)
        self.assertEqual(first["scores"],second["scores"])
        self.assertEqual(first["score_coverage"]["test"],{
            "reports_by_mask":{"1111":1,"0000":1}, "complete_reports":1,
            "complete_report_sums":{"total":10,"baseline":3,"candidate":4,"regressions":1},
            "all_reports_complete":False})
        self.assertEqual(second["score_coverage"]["test"],{
            "reports_by_mask":{"1100":1,"0011":1}, "complete_reports":0,
            "complete_report_sums":None, "all_reports_complete":False})

    def test_all_256_joint_masks_both_splits_and_paths(self):
        result=witness(batch,True)
        self.assertEqual(result["checked_split_paths"],1024)
        self.assertEqual(result["matching_coverage"],1024)

    def test_null_missing_and_observed_zero(self):
        self.write("a",{"test":{"total":0,"baseline":0,"candidate":0,"regressions":0}})
        self.write("b",{"test":{"total":None,"baseline":None,"candidate":None,"regressions":None}})
        self.write("c",None)
        got=self.scan(include_score_coverage=True)["score_coverage"]
        self.assertEqual(got["test"]["reports_by_mask"],{"1111":1,"0000":2})
        self.assertEqual(got["test"]["complete_report_sums"],
                         dict(total=0,baseline=0,candidate=0,regressions=0))
        self.assertEqual(got["validation"]["reports_by_mask"],{"0000":3})
        self.assertIsNone(got["validation"]["complete_report_sums"])

    def test_empty_hour_is_not_complete_evidence(self):
        got=self.scan(include_score_coverage=True)["score_coverage"]
        for split in got.values():
            self.assertEqual(split,dict(reports_by_mask={},complete_reports=0,
                complete_report_sums=None,all_reports_complete=False))

    def test_default_and_read_only(self):
        p=self.write("a",{"test":{"total":2,"baseline":1,"candidate":1,"regressions":0}})
        original=(p.read_bytes(),p.stat().st_mtime_ns)
        off=self.scan()
        on=self.scan(include_score_coverage=True)
        self.assertTrue(on.pop("score_coverage")["test"]["all_reports_complete"])
        self.assertEqual(off,on)
        self.assertNotIn("score_coverage",off)
        self.assertEqual(original,(p.read_bytes(),p.stat().st_mtime_ns))

    def test_multi_hour_scopes_not_mixed_and_single_exact(self):
        self.write("a",{"test":{"total":2,"baseline":1,"candidate":1,"regressions":1}},0)
        self.write("b",{"test":{"total":3}},1)
        self.write("c",{"test":{"baseline":2}},2)
        got=batch.scan_hours(self.root,HOURS[:2],include_score_coverage=True)
        self.assertEqual(got,{h:member.scan_hour(self.root,h,h+ONE_HOUR,
            include_score_coverage=True) for h in HOURS[:2]})
        self.assertEqual(got[HOURS[0]]["score_coverage"]["test"]["reports_by_mask"],{"1111":1})
        self.assertEqual(got[HOURS[1]]["score_coverage"]["test"]["reports_by_mask"],{"1000":1})

    def test_infeasible_counts_still_fail_without_partial_result(self):
        self.write("a",{"test":{"total":1,"baseline":1,"candidate":0,"regressions":0}})
        with self.assertRaisesRegex(member.ScanError,"^invalid_report$"):
            self.scan(include_score_coverage=True)
        with self.assertRaisesRegex(member.ScanError,"^invalid_report$"):
            batch.scan_hours(self.root,HOURS[:2],include_score_coverage=True)

    def test_option_rejects_nonboolean(self):
        for val in (1,"true",None):
            with self.assertRaises(ValueError):
                self.scan(include_score_coverage=val)
            with self.assertRaises(ValueError):
                batch.scan_hours(self.root,HOURS[:2],include_score_coverage=val)


if __name__ == "__main__":
    unittest.main()
