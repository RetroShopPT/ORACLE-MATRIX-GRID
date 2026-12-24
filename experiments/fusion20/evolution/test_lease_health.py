"""Synthetic fixture only. No worker, lease acquisition, queue, or live files."""
import itertools
import json
from pathlib import Path
import tempfile
import re
import unittest

from lease_health import summarize, read_snapshot, MAX_SNAPSHOT_BYTES

START = 100

def record(slot, kind):
    row = dict(slot=slot, record_slot=slot, observed_at=slot*300+1,
               interval_seconds=300, audit_present=False, training=False,
               promoted=False, reason=None)
    if kind == "L":
        row.update(status="deferred", reason="lock_unavailable")
    elif kind == "P":
        row.update(status="practice_checked", audit_present=True)
    elif kind == "D":
        row.update(status="deferred", reason="other")
    elif kind == "A":
        row.update(status="audited")
    elif kind == "?":
        return dict(slot=slot, missing=True)
    else:
        raise AssertionError(kind)
    return row

def fixture(pattern):
    return [record(START+i, kind) for i,kind in enumerate(pattern)]

class LeaseHealthTests(unittest.TestCase):
    def test_equal_counts_different_run(self):
        a,b = fixture("LLLLLLPPPPPP"),fixture("LPLPLPLPLPLP")
        left,right = [summarize(START,START+12,rows) for rows in (a,b)]
        self.assertEqual(left["counts"],right["counts"])
        self.assertEqual((left["longest_lock_run"],right["longest_lock_run"]),(6,1))

    def test_cross_hour_streak_and_last_check(self):
        r=summarize(START,START+24,fixture("P"*5+"L"*19))
        self.assertEqual(r["trailing_lock_run"],19)
        self.assertEqual(r["longest_lock_run"],19)
        self.assertEqual(r["last_practice_slot"],START+4)
        self.assertEqual(r["trailing_run_first_slot"],START+5)
        self.assertEqual(r["last_practice_observed_at"],(START+4)*300+1)

    def test_missing_and_unreadable_break_streak(self):
        rows=fixture("LL?LL")
        rows[2]={"slot":START+2,"unreadable":True}
        for data in (rows,rows[:2]+rows[3:]):
            r=summarize(START,START+5,data)
            self.assertEqual(r["longest_lock_run"],2)
            self.assertEqual(r["trailing_lock_run"],2)
            self.assertEqual(r["counts"]["unknown"],1)

    def test_malformed_and_contradictory_evidence(self):
        for mutate in (
            lambda row:row.update(record_slot=999),
            lambda row:row.update(observed_at=START*300+300),
            lambda row:row.update(interval_seconds=600),
            lambda row:row.update(audit_present=True),
            lambda row:row.update(training=True),
            lambda row:row.update(promoted=True),
        ):
            rows=fixture("L");mutate(rows[0])
            r=summarize(START,START+1,rows)
            self.assertEqual(r["counts"]["invalid"],1)
            self.assertEqual(r["trailing_lock_run"],0)
        rows=fixture("P");rows[0]["audit_present"]=False
        self.assertEqual(summarize(START,START+1,rows)["last_practice_slot"],None)

    def test_other_deferral_and_non_practice_audit(self):
        r=summarize(START,START+5,fixture("LLDAL"))
        self.assertEqual(r["longest_lock_run"],2)
        self.assertEqual(r["trailing_lock_run"],1)
        self.assertEqual(r["counts"]["other_deferral"],1)
        self.assertEqual(r["counts"]["other_observed"],1)
        self.assertIsNone(r["last_practice_slot"])

    def test_duplicate_out_of_range_and_invalid_bounds(self):
        rows=fixture("LL")
        for a,b,data in ((START,START+2,rows+[rows[0]]),
                         (START,START+1,rows),
                         (True,START+2,rows),
                         (START,START,[]),
                         (START,START+2017,[])):
            with self.assertRaises(ValueError):
                summarize(a,b,data)

    def test_snapshot_ingress(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"snapshot.json"
            good=json.dumps(dict(start=START,end=START+1,records=fixture("L"))).encode()
            p.write_bytes(good)
            self.assertEqual(read_snapshot(p)["start"],START)
            for raw in (b'{"start":1,"start":2,"end":3,"records":[]}',
                        b'{"start":1,"end":NaN,"records":[]}',
                        b'{"start":1,"end":2,"records":[{"slot":1,"slot":1}]}',
                        bytes([255]), b' '*(MAX_SNAPSHOT_BYTES+1)):
                p.write_bytes(raw)
                with self.assertRaises(ValueError):
                    read_snapshot(p)

    def test_exhaustive_independent_regex_reference(self):
        # Exhaustive 4^7 patterns, reference from string runs, not production loop.
        for pattern in map("".join,itertools.product("LPD?",repeat=7)):
            r=summarize(START,START+7,fixture(pattern))
            longest=max(map(len,re.findall("L+",pattern)),default=0)
            tail=len(pattern)-len(pattern.rstrip("L"))
            last=pattern.rfind("P")
            self.assertEqual(r["longest_lock_run"],longest,pattern)
            self.assertEqual(r["trailing_lock_run"],tail,pattern)
            self.assertEqual(r["last_practice_slot"],None if last<0 else START+last,pattern)

if __name__ == "__main__":
    unittest.main()
