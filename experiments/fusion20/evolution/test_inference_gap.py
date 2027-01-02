import json
import unittest
from datetime import datetime, timezone

from inference_gap import diagnose
from lease_health import summarize
from test_lease_health import record


def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


class GapTests(unittest.TestCase):
    def setUp(self):
        self.window = dict(start=99, end=107, records=[record(100, "L")])
        self.a = dict(at=32101, observed_at=stamp(32090), marker_started=30100,
                      marker_sha="a"*64, stable=True, health_http=200,
                      inventory="ready", scope="local_capability_only",
                      worker="resource_deferred", reason="inference",
                      residents=0, secondary=0, last_slot=100, last_cycle=30001)
        self.b = dict(self.a, at=32180, observed_at=stamp(32150))

    def check(self, **kw):
        return diagnose(self.window, self.a, dict(self.b, **kw),
                        budget_seconds=280, worker_max_age=120)

    def test_silent_tail_preserves_unknowns(self):
        d = self.check()
        self.assertEqual(d["slots"], summarize(**self.window))
        self.assertEqual(d["slots"]["counts"]["unknown"], 7)
        self.assertEqual(d["slots"]["trailing_lock_run"], 0)
        self.assertEqual(d["trailing_absent"], 6)
        self.assertEqual(d["status"], "persistent_marker_with_inference_deferrals")
        self.assertTrue(d["inventory_ready_both"] and d["empty_residency_both"])
        self.assertEqual(d["marker_age_seconds"], 2080)
        self.assertNotIn("a"*64, json.dumps(d))

    def test_no_permission_or_inference_claim(self):
        for d in (self.check(), self.check(stable=False), self.check(residents=1)):
            for key in ("automatic_recovery_allowed", "continuous_inference_proven", "dispatch_verified"):
                self.assertIs(d[key], False)
            self.assertIsNone(d["lease_available"])

    def test_duplicate_or_stale_heartbeat(self):
        for t in (32090, 32085, 32099):
            self.assertEqual(self.check(observed_at=stamp(t))["status"], "inconclusive")
        self.a["observed_at"] = stamp(31900)
        self.assertEqual(self.check()["status"], "inconclusive")

    def test_no_marker_or_changed(self):
        for change in (dict(stable=False), dict(marker_sha="b"*64), dict(marker_started=30101),
                       dict(marker_sha=None, marker_started=None), dict(reason="capacity"),
                       dict(worker="completed")):
            self.assertEqual(self.check(**change)["status"], "inconclusive")

    def test_recent_or_unrelated(self):
        for at in (30000, 30301):
            self.a["marker_started"] = self.b["marker_started"] = at
            self.assertEqual(self.check()["status"], "inconclusive")
        self.a.update(marker_started=30100, at=30380, observed_at=stamp(30370))
        self.assertEqual(self.check()["status"], "inconclusive")

    def test_unavailable_or_resident(self):
        for change in (dict(secondary=None), dict(residents=False), dict(residents=1)):
            self.assertIs(self.check(**change)["empty_residency_both"], False)
        self.assertFalse(self.check(health_http=503)["inventory_ready_both"])

    def test_invalid_times_and_types(self):
        for change in (dict(at=True), dict(at=float("inf")), dict(at=32400),
                       dict(at=32101), dict(marker_started=32181),
                       dict(marker_sha=""), dict(observed_at=stamp(32182)),
                       dict(observed_at="2026-01-01"), dict(stable=1)):
            with self.assertRaises(ValueError):
                self.check(**change)

    def test_explicit_gap_and_unreadable(self):
        self.window["records"].append({"slot": 106, "missing": True})
        self.assertEqual(self.check()["trailing_absent"], 6)
        self.window["records"][-1]["unreadable"] = True
        self.assertEqual(self.check()["status"], "inconclusive")

    def test_partial_or_resumed_window(self):
        for change in (dict(last_slot=101), dict(last_cycle=30002), dict(last_slot=100.0)):
            self.assertEqual(self.check(**change)["status"], "inconclusive")
        for rows in ([], [record(106, "P")], [record(101, "L")],
                     [dict(slot=102, unreadable=True)], [dict(slot=104, status="bad")]):
            self.window["records"] = rows
            self.assertEqual(self.check()["status"], "inconclusive")

    def test_independent_signal_combinations(self):
        # Four independently varied observations. Only their conjunction
        # can explain the silent tail, for any inventory or residency state.
        from itertools import product
        positives = 0
        for same, advances, deferred, silent, ready, empty in product((False, True), repeat=6):
            self.window["records"] = [record(100, "L")]
            if not silent:
                self.window["records"].append(record(106, "P"))
            result = self.check(marker_sha=("a" if same else "b") * 64,
                                observed_at=stamp(32150 if advances else 32090),
                                reason="inference" if deferred else "resources",
                                inventory="ready" if ready else "unavailable",
                                secondary=0 if empty else 1)
            positive = result["status"] == "persistent_marker_with_inference_deferrals"
            self.assertEqual(positive, same and advances and deferred and silent)
            self.assertEqual(result["slots"], summarize(**self.window))
            positives += positive
        self.assertEqual(positives, 4)
