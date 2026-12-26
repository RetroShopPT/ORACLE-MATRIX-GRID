"""Synthetic batch reconstruction properties; no real reports or writes."""
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench_hourly_membership import START, report
from bench_hourly_batch import ONE_HOUR, HOURS
from hourly_membership import ScanError, scan_hour, _read_report
from hourly_batch_membership import scan_hours


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, stamp=None, raw=None, **changes):
        path = self.root/name/"report.json"
        path.parent.mkdir()
        if raw is None:
            obj = report(START.isoformat() if stamp is None else stamp)
            obj.update(changes)
            raw = json.dumps(obj).encode()
        path.write_bytes(raw)
        past = (START-dt.timedelta(days=7)).timestamp()
        os.utime(path, (past,past))
        return path

    def scan(self, starts=HOURS, **kw):
        return scan_hours(self.root, starts, **kw)

    def test_six_hours_disjoint_and_same_single_results(self):
        expected = {}
        for i,h in enumerate(HOURS):
            p = self.write(f"run-{i}", h.isoformat())
            expected[h] = (p.parent.name, hashlib.sha256(p.read_bytes()).hexdigest())
        batch = self.scan()
        self.assertEqual(list(batch), list(HOURS))
        self.assertEqual(batch, {h: scan_hour(self.root,h,h+ONE_HOUR) for h in HOURS})
        for h,(name,sha) in expected.items():
            self.assertEqual([(r["run"],r["report_sha256"]) for r in batch[h]["reports"]], [(name,sha)])
            self.assertEqual(batch[h]["windows"]["reports"], 1)
            self.assertEqual(batch[h]["windows"]["optimizer_updates"],40)

    def test_single_hour_delegates_to_unchanged_path(self):
        self.write("a")
        with patch("hourly_batch_membership.scan_hour", wraps=scan_hour) as witness:
            actual = self.scan((START,))
        witness.assert_called_once()
        self.assertEqual(actual[START],scan_hour(self.root,START,START+ONE_HOUR))

    def test_numeric_adjacent_boundary_not_rounded_into_next_hour(self):
        boundary = HOURS[1].timestamp()
        self.write("before",math.nextafter(boundary,-math.inf))
        self.write("at",boundary)
        self.write("after",math.nextafter(boundary,math.inf))
        self.write("end",HOURS[2].timestamp())
        got = self.scan(HOURS[:2])
        self.assertEqual([r["run"] for r in got[HOURS[0]]["reports"]],["before"])
        self.assertEqual({r["run"] for r in got[HOURS[1]]["reports"]},{"at","after"})

    def test_offset_and_gap(self):
        self.write("a","2000-01-01T04:30:00-05:30")  # 10:00 UTC
        self.write("gap",HOURS[1].isoformat())
        self.write("b","2000-01-01T17:30:00+05:30")  # 12:00 UTC
        selected = (HOURS[2], HOURS[0])
        got = self.scan(selected)
        self.assertEqual(list(got),[HOURS[0],HOURS[2]])
        self.assertEqual([r["run"] for r in got[HOURS[0]]["reports"]],["a"])
        self.assertEqual([r["run"] for r in got[HOURS[2]]["reports"]],["b"])

    def test_empty_hour_is_not_missing_scan(self):
        self.write("a")
        (self.root/"unfinished").mkdir()
        got = self.scan(HOURS[:2])
        self.assertEqual(got[HOURS[1]]["windows"]["reports"],0)
        self.assertTrue(got[HOURS[1]]["scan_completed"])
        self.assertEqual(got[HOURS[1]]["unfinished"],1)

    def test_identical_payload_distinct_directory_names(self):
        self.write("a"); self.write("b")
        rows=self.scan(HOURS[:2])[START]["reports"]
        self.assertEqual([r["run"] for r in rows],["a","b"])
        self.assertEqual(rows[0]["report_sha256"],rows[1]["report_sha256"])

    def test_read_once_shared_budget_and_metadata_not_per_hour(self):
        p=self.write("a")
        q=self.write("b",HOURS[1].isoformat())
        size=p.stat().st_size+q.stat().st_size
        with patch("hourly_batch_membership._read_report",wraps=_read_report) as witness:
            results=self.scan(max_total_bytes=size,max_entries=2)
            self.assertEqual(witness.call_count,2)
        for h in HOURS:
            self.assertEqual(results[h]["scanned_reports"],2)
            self.assertEqual(results[h]["scanned_bytes"],size)
        with self.assertRaisesRegex(ScanError,"^byte_limit$"):
            self.scan(max_total_bytes=size-1)
        with self.assertRaisesRegex(ScanError,"^entry_limit$"):
            self.scan(max_entries=1)

    def test_read_only_payloads_and_mtime(self):
        p=self.write("a");q=self.write("b",HOURS[3].isoformat())
        before=[(x.read_bytes(),x.stat().st_mtime_ns) for x in (p,q)]
        self.scan()
        self.assertEqual(before,[(x.read_bytes(),x.stat().st_mtime_ns) for x in (p,q)])

    def test_bad_json_outside_hours_aborts_whole_batch(self):
        self.write("valid")
        self.write("bad",raw=b'{"observed_at":1e9999}')
        with self.assertRaisesRegex(ScanError,"^invalid_report$"):
            self.scan()

    def test_invalid_count_in_last_hour_aborts_whole_batch(self):
        self.write("valid")
        self.write("bad",HOURS[-1].isoformat(),optimizer_updates=True)
        with self.assertRaisesRegex(ScanError,"^invalid_report$"):
            self.scan()

    def test_invalid_count_in_unselected_gap_not_parsed_as_metrics(self):
        self.write("bad",HOURS[1].isoformat(),optimizer_updates=True)
        got=self.scan((START,HOURS[2]))
        self.assertTrue(all(r["scan_completed"] for r in got.values()))
        self.assertTrue(all(r["windows"]["reports"]==0 for r in got.values()))

    def test_mutation_aborts_whole_batch(self):
        self.write("valid")
        def changed(*args):
            payload=_read_report(*args)
            (self.root/"new-entry").mkdir(exist_ok=True)
            return payload
        with patch("hourly_batch_membership._read_report",side_effect=changed):
            with self.assertRaisesRegex(ScanError,"^directory_changed$"):
                self.scan()

    def test_invalid_start_collection_rejected_before_io(self):
        bad=[[],None,START,iter(HOURS),(START,START),
             (START.replace(tzinfo=None),), (START.replace(minute=1),),
             (START.astimezone(dt.timezone(dt.timedelta(hours=1))),),
             tuple(START+i*ONE_HOUR for i in range(25))]
        for starts in bad:
            with self.subTest(starts=starts), self.assertRaises(ValueError):
                scan_hours(self.root/"missing",starts)

    def test_24_hour_limit_and_inclusive_first_exclusive_last(self):
        hours=tuple(START+i*ONE_HOUR for i in range(24))
        self.write("first",hours[0].isoformat())
        self.write("last",hours[-1].isoformat())
        self.write("out",(hours[-1]+ONE_HOUR).isoformat())
        got=self.scan(hours)
        self.assertEqual(len(got),24)
        self.assertEqual(sum(r["windows"]["reports"] for r in got.values()),2)

    def test_zero_offset_civil_timezone_is_normalized_before_arithmetic(self):
        class Transition(dt.tzinfo):
            def utcoffset(self, d):
                return dt.timedelta(hours=0 if d.hour <= START.hour else 1)
        civil = START.replace(tzinfo=Transition())
        self.write("a",(START+dt.timedelta(minutes=59)).isoformat())
        self.write("b",HOURS[1].isoformat())
        got = self.scan((civil,))
        self.assertEqual(list(got),[START])
        self.assertIs(next(iter(got)).tzinfo,dt.timezone.utc)
        self.assertEqual([r["run"] for r in got[START]["reports"]],["a"])

    def test_impossible_final_hour_rejected_without_scan(self):
        with self.assertRaises(ValueError):
            self.scan((dt.datetime(9999,12,31,23,tzinfo=dt.timezone.utc),))

    def test_linked_report_rejected_by_shared_guards(self):
        target=self.write("a")
        (self.root/"b").mkdir()
        try:
            (self.root/"b"/"report.json").symlink_to(target)
        except OSError:
            self.skipTest("symlink not available")
        with self.assertRaisesRegex(ScanError,"^nonregular_report$"):
            self.scan()


if __name__=="__main__":
    unittest.main()
