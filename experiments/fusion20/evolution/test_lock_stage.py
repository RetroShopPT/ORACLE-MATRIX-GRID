import errno
import json
import os
import unittest

from bench_lock_stage import simulated, windows
from lock_stage import observe


class StageTests(unittest.TestCase):
    def test_denials(self):
        outcome = simulated()
        self.assertEqual(outcome["baseline"], ["busy", "busy", "failed"])
        self.assertEqual(outcome["pre_entry_distinct"], [1, 2])
        self.assertEqual([r["errno"] for r in outcome["records"]], [13] * 3)

    def test_identity_privacy_and_one_attempt(self):
        records, calls = [], []
        error = PermissionError(errno.EACCES, "sensitive", "/private")
        error.winerror = 5

        def denied():
            calls.append(1)
            raise error

        with self.assertRaises(PermissionError) as ctx:
            observe("publish", denied, records)
        self.assertIs(ctx.exception, error)
        self.assertEqual(calls, [1])
        self.assertEqual(records, [dict(stage="publish", errno=13, winerror=5)])

    def test_unknown_codes(self):
        records = []
        error = OSError("private")
        error.winerror = "private"

        def fail():
            raise error

        with self.assertRaises(OSError):
            observe("acquire_byte", fail, records)
        self.assertEqual(records, [dict(stage="acquire_byte", errno=None, winerror=None)])
        self.assertNotIn("private", json.dumps(records))

    def test_success_and_unrelated_error(self):
        result, records = object(), []
        self.assertIs(observe("open_lock", lambda: result, records), result)
        with self.assertRaises(ZeroDivisionError):
            observe("publish", lambda: 1 / 0, records)
        self.assertEqual(records, [])

    def test_reject_invalid_instrumentation_before_io(self):
        for stage, sink in (("bad", []), (None, []), ("open_lock", None)):
            with self.assertRaises(ValueError):
                observe(stage, lambda: self.fail("unexpected call"), sink)

    @unittest.skipUnless(os.name == "nt", "requires Windows file sharing")
    def test_windows_fixture(self):
        result = windows()
        self.assertEqual(result["pre_entry_distinct"], [1, 2])
        self.assertEqual([r["errno"] for r in result["records"][:2]], [13, 13])
