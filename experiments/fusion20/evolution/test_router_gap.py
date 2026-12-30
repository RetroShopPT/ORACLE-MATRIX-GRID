import json
import unittest

from bench_router_gap import make_case, replay, score
from router_gap import review


class RouterGapTests(unittest.TestCase):
    def setUp(self):
        (self.window, self.before, self.after), self.rows = make_case([True]*8)

    def check(self, **kw):
        return review(self.window, self.before, self.after, watchdog=self.rows,
                      budget_seconds=280, worker_max_age=120, **kw)

    def no_signal(self):
        result = self.check()
        self.assertEqual(result["router_gap"], "inconclusive")
        self.assertIsNone(result["limit_in_window"])
        self.assertIs(result["automatic_recovery_allowed"], False)

    def test_paired(self):
        self.assertEqual(score(), dict(hits=0, false_alarms=0, missed=1, controls=255))
        self.assertEqual(score(review), dict(hits=1, false_alarms=0, missed=0, controls=255))

    def test_keep_existing_evidence_and_never_grant_access(self):
        result = self.check()
        base = replay(None, (self.window, self.before, self.after), self.rows)
        self.assertLessEqual(base.items(), result.items())
        self.assertEqual(result["unavailable_samples"], 3)
        self.assertIsNone(result["lease_available"])
        self.assertFalse(result["automatic_recovery_allowed"] or result["cause_proven"])
        self.assertNotIn("pid", json.dumps(result))
        self.assertNotIn("a"*64, json.dumps(result))

    def test_time_correlation_is_optional_and_not_attribution(self):
        for limit, expected in [(1100, False), (1101, True), (1400, True), (1401, False),
                                (True, None), (0, None), (-1, None), ("1200", None)]:
            out = self.check(task_start=30000, limit_seconds=limit)
            self.assertIs(out["limit_in_window"], expected)
            self.assertFalse(out["cause_proven"])
        for start in [None, True, 32000, float("nan")]:
            self.assertIsNone(self.check(task_start=start, limit_seconds=100)["limit_in_window"])

    def test_unknown_presence_timeout_pid_reuse_or_conflict(self):
        for sample in self.before, self.after:
            for change in (dict(owner_present=None), dict(owner_present=0),
                           dict(owner_present=True), dict(probe="TimeoutError"),
                           dict(pid=True), dict(pid=0), dict(pid=457),
                           dict(health_http=200), dict(probe=None)):
                original = sample.copy()
                sample.update(change)
                self.no_signal()
                sample.clear()
                sample.update(original)

    def test_incomplete_or_duplicate_history(self):
        original = self.rows
        for records in [None, [], original[1:], original[:2], original[::-1],
                        original*2, original+[None], original*505]:
            self.rows = records
            self.no_signal()
        self.rows = original
        self.window["records"].pop()
        self.no_signal()

    def test_watchdog_contradictions(self):
        for change in [dict(at=31700), dict(at=True), dict(at=31101),
                       dict(at=float("inf")), dict(router="ready"), dict(quarantine=1),
                       dict(reservation="released"), dict(fusion="unknown"), dict(id=2.0)]:
            original = self.rows[1].copy()
            self.rows[1].update(change)
            self.no_signal()
            self.rows[1] = original

    def test_no_stale_or_future_watchdog(self):
        for shift in (-200, 200):
            self.setUp()
            for row in self.rows:
                row["at"] += shift
            self.no_signal()

    def test_minimum_separation(self):
        self.rows.pop()
        self.after["at"] = 32102
        self.rows[0]["at"] = 31400
        self.rows[1]["at"] = 31600
        self.rows[2]["at"] = 31900
        self.after["observed_at"] = "1970-01-01T08:55:02+00:00"
        self.assertEqual(self.check()["router_gap"], "owner_absent_router_refused")
        self.rows[1]["at"] = 31700
        self.no_signal()

    def test_longer_history_and_advancing_watchdog(self):
        for n in range(3, 10):
            self.setUp()
            self.before["marker_started"] = self.after["marker_started"] = 30002
            # Consecutive positive measurements, with small clock jitter.
            self.rows = [dict(self.rows[0 if i == 0 else 1], id=42+i,
                              at=32150 - (n-1-i)*262 + i%3) for i in range(n)]
            result = self.check()
            self.assertEqual(result["unavailable_samples"], n-1)
            self.rows[-1]["router"] = "ready"
            self.no_signal()
