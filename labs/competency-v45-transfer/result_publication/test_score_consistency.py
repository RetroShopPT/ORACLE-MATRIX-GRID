"""No real evaluations; regressions for experimental paired-count validation."""
import json
from pathlib import Path
import tempfile
import unittest

from bench_hourly_batch import HOURS, ONE_HOUR
from bench_hourly_membership import report
from bench_score_consistency import KEYS, WITNESSES, cases, classify, witness
import hourly_membership as member
import hourly_batch_membership as batch


class ScoreConsistencyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, obj):
        f = self.root/name/"report.json"
        f.parent.mkdir()
        f.write_text(json.dumps(obj))
        return f

    def scan(self):
        return member.scan_hour(self.root,HOURS[0],HOURS[0]+ONE_HOUR)

    def test_all_known_or_unknown_small_tuples_against_outcome_cells(self):
        universe, feasible = cases()
        self.assertEqual(len(universe),2401)
        self.assertEqual(len(feasible),601)
        self.assertEqual(classify(member),dict(valid_accepted=601,invalid_rejected=1800,
                         invalid_accepted=0,valid_rejected=0))

    def test_every_witness_rejected_in_both_splits_and_scan_paths(self):
        self.assertEqual(witness(member,batch),{"invalid_report":28})

    def test_compensating_valid_record_cannot_mask_impossible_counts(self):
        for name,counts in (("bad",(4,3,1,1)),("good",(20,8,8,4))):
            obj=report(HOURS[0].isoformat())
            obj["scores"]["test"]=dict(zip(KEYS,counts))
            self.write(name,obj)
        # Aggregate (24,11,9,5) is feasible; individual bad report is not.
        self.assertEqual(member._score_counts(dict(zip(KEYS,(24,11,9,5)))),(24,11,9,5))
        with self.assertRaisesRegex(member.ScanError,"^invalid_report$"):
            self.scan()

    def test_partial_unknown_fields_preserve_existing_projection(self):
        obj=report(HOURS[0].isoformat())
        obj["scores"]={"validation":{"total":None,"baseline":3,"regressions":None},
                       "test":{"total":10,"candidate":5,"regressions":3}}
        f=self.write("a",obj)
        original=(f.read_bytes(),f.stat().st_mtime_ns)
        self.assertEqual(self.scan()["scores"],{"validation_baseline":3,"test_total":10,
                         "test_candidate":5,"test_regressions":3})
        self.assertEqual((f.read_bytes(),f.stat().st_mtime_ns),original)

    def test_zero_and_arbitrary_precision(self):
        for i,counts in enumerate(((0,0,0,0),(10**50,10**50,0,10**50),
                                   (10**50,0,10**50,0))):
            obj=report(HOURS[0].isoformat())
            obj["scores"]["test"]=dict(zip(KEYS,counts))
            self.write(str(i),obj)
        self.assertEqual(self.scan()["scores"]["test_total"],2*10**50)

    def test_bad_types_rejected_even_without_total(self):
        for value in (True,-1,1.0,"1",[]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                member._score_counts({"baseline":value})

    def test_invalid_out_of_requested_hour_not_counted(self):
        obj=report(HOURS[2].isoformat())
        obj["scores"]["test"]=dict(zip(KEYS,WITNESSES[0]))
        self.write("outside",obj)
        self.assertEqual(self.scan()["scores"],{})
        got=batch.scan_hours(self.root,HOURS[:2])
        self.assertTrue(all(not row["scores"] for row in got.values()))
        with self.assertRaisesRegex(member.ScanError,"^invalid_report$"):
            batch.scan_hours(self.root,HOURS[:3])

    def test_missing_score_groups_remain_unknown(self):
        obj=report(HOURS[0].isoformat())
        del obj["scores"]
        self.write("unknown",obj)
        self.assertEqual(self.scan()["scores"],{})


if __name__=="__main__":
    unittest.main()
