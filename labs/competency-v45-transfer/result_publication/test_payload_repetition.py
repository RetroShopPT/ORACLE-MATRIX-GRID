"""Regression cases for fingerprint repetition; synthetic bytes only."""
import json
from pathlib import Path
import tempfile
import unittest

import hourly_membership as member
import hourly_batch_membership as batch
from bench_payload_repetition import raw_payload, expected, witness
from bench_hourly_batch import HOURS, ONE_HOUR


class PayloadRepetitionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, payload):
        p = self.root/name/"report.json"
        p.parent.mkdir()
        p.write_bytes(payload)
        return p

    def scan(self, **kw):
        return member.scan_hour(self.root,HOURS[0],HOURS[0]+ONE_HOUR,**kw)

    def test_exhaustive_assignments(self):
        got = witness(batch.scan_hours,True)
        self.assertEqual(got["exact_audits"],512)
        self.assertEqual(got["repeat_detected"],464)
        self.assertEqual(got["false_positives"],0)

    def test_same_batch_different_payload_not_repeated(self):
        rows = [raw_payload(HOURS[0],i) for i in range(3)]
        for i,payload in enumerate(rows):
            self.write(str(i),payload)
        got = self.scan(include_payload_repetition=True)
        self.assertEqual(got["payload_repetition"],expected(rows))
        self.assertEqual(got["payload_repetition"]["repeat_occurrences"],0)
        self.assertEqual(len({json.loads(r)["batch_split_sha256"]["train"] for r in rows}),1)

    def test_semantically_equal_different_bytes_not_repeated(self):
        raw = raw_payload(HOURS[0],1)
        pretty = json.dumps(json.loads(raw),indent=2).encode()
        self.write("a",raw)
        self.write("b",pretty)
        self.assertEqual(self.scan(include_payload_repetition=True)
                         ["payload_repetition"]["distinct_payload_sha256"],2)

    def test_unknown_vs_zero_and_false(self):
        first = raw_payload(HOURS[0],0)  # missing presentations, known zero updates, false accepted
        second = raw_payload(HOURS[0],1) # known zero presentations, true accepted
        for i in range(3):
            self.write("a"+str(i),first)
        got = self.scan(include_payload_repetition=True)["payload_repetition"]["repeat_occurrence_fields"]
        self.assertEqual(got["train_presentations"],{"known_occurrences":0,"sum":None})
        self.assertEqual(got["optimizer_updates"],{"known_occurrences":2,"sum":0})
        self.assertEqual(got["accepted_experimental"],{"known_occurrences":2,"true_occurrences":0})
        for i in range(2):
            self.write("b"+str(i),second)
        got = self.scan(include_payload_repetition=True)["payload_repetition"]["repeat_occurrence_fields"]
        self.assertEqual(got["train_presentations"],{"known_occurrences":1,"sum":0})
        self.assertEqual(got["accepted_experimental"],{"known_occurrences":3,"true_occurrences":1})

    def test_empty_hour_and_no_mutation(self):
        raw = raw_payload(HOURS[1],1)
        p = self.write("a",raw)
        before = p.stat().st_mtime_ns
        got = self.scan(include_payload_repetition=True)
        self.assertEqual(got["payload_repetition"],expected([]))
        self.assertEqual(p.read_bytes(),raw)
        self.assertEqual(p.stat().st_mtime_ns,before)

    def test_legacy_and_score_coverage_unchanged(self):
        raw = raw_payload(HOURS[0],2)
        for i in range(3):
            self.write(str(i),raw)
        off = self.scan(include_score_coverage=True)
        on = self.scan(include_score_coverage=True,include_payload_repetition=True)
        self.assertEqual(on.pop("payload_repetition"),expected([raw]*3))
        self.assertEqual(on,off)
        self.assertNotIn("payload_repetition",off)
        self.assertEqual(on["windows"]["reports"],3)
        self.assertEqual(on["windows"]["presentations"],240)

    def test_multi_hour_scoped_and_single_exact(self):
        for h,n in [(0,2),(1,3),(3,4)]:
            for i in range(n):
                self.write(f"{h}-{i}",raw_payload(HOURS[h],1))
        got = batch.scan_hours(self.root,HOURS[:2],include_score_coverage=True,
                               include_payload_repetition=True)
        self.assertEqual(got,{h:member.scan_hour(self.root,h,h+ONE_HOUR,
             include_score_coverage=True,include_payload_repetition=True) for h in HOURS[:2]})
        self.assertEqual([got[h]["payload_repetition"]["repeat_occurrences"] for h in HOURS[:2]],[1,2])

    def test_validation_still_fails_without_partial_result(self):
        good = raw_payload(HOURS[0],1)
        bad = json.loads(good)
        bad["train_presentations"] = -1
        self.write("a",good)
        self.write("b",json.dumps(bad).encode())
        for requested in (HOURS[:1],HOURS[:2]):
            with self.assertRaisesRegex(member.ScanError,"^invalid_report$"):
                batch.scan_hours(self.root,requested,include_payload_repetition=True)

    def test_option_rejects_nonbool(self):
        for invalid in (1,"true",None):
            for requested in (HOURS[:1],HOURS[:2]):
                with self.assertRaisesRegex(ValueError,"boolean payload repetition"):
                    batch.scan_hours(self.root,requested,include_payload_repetition=invalid)


if __name__ == "__main__":
    unittest.main()
