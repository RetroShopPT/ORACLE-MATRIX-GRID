"""Synthetic cross-window comparisons, no network or access to live state."""
import copy
import unittest

from inference_gap import diagnose
from lease_health import MAX_SLOTS, summarize
from test_inference_gap import stamp
from test_lease_health import record


def fixture(gap=18):
    anchor = 100
    end = anchor + 1 + gap
    cut = end - 12
    prefix = dict(start=anchor, end=cut, records=[record(anchor, "L")] +
                  [record(i, "?") for i in range(anchor+1, cut)])
    current = dict(start=cut, end=end, records=[record(i, "?") for i in range(cut, end)])
    first = dict(at=end*300+10, observed_at=stamp(end*300+1),
                 marker_started=30100, marker_sha="c"*64, stable=True,
                 worker="resource_deferred", reason="inference",
                 last_slot=anchor, last_cycle=30001)
    second = dict(first, at=end*300+90, observed_at=stamp(end*300+75))
    return current, prefix, first, second


def check(current, prefix, first, second):
    return diagnose(current, first, second, history=prefix,
                    budget_seconds=280, worker_max_age=120)


class HistoryTests(unittest.TestCase):
    def test_rollover_against_full_window(self):
        for gap in (12, 13, 18, 24, 288, MAX_SLOTS-1):
            cur, pre, a, b = fixture(gap)
            saved = copy.deepcopy((cur, pre, a, b))
            full = dict(start=pre["start"], end=cur["end"],
                        records=pre["records"] + cur["records"])
            self.assertEqual(check(cur, None, a, b)["status"], "inconclusive")
            result = check(cur, pre, a, b)
            self.assertEqual(result["status"], "persistent_marker_with_inference_deferrals")
            self.assertEqual(result["status"], check(full, None, a, b)["status"])
            self.assertEqual(result["absent_since_last_cycle"], gap)
            self.assertEqual(result["slots"], summarize(**cur))
            self.assertEqual(result["trailing_absent"], 12)
            self.assertEqual(result["slots"]["counts"]["unknown"], 12)
            self.assertIsNone(result["lease_available"])
            for key in ("automatic_recovery_allowed", "continuous_inference_proven",
                        "dispatch_verified"):
                self.assertIs(result[key], False)
            self.assertEqual(saved, (cur, pre, a, b))

    def test_unordered_evidence(self):
        cur, pre, a, b = fixture()
        observed = check(cur, pre, a, b)
        cur["records"].reverse()
        pre["records"].reverse()
        self.assertEqual(check(cur, pre, a, b), observed)

    def test_every_missing_position_requires_explicit_evidence(self):
        for part in (0, 1):
            for i in range(len(fixture()[part]["records"])):
                args = fixture()
                args[part]["records"].pop(i)
                self.assertEqual(check(*args)["status"], "inconclusive")

    def test_ambiguous_or_resumed_history(self):
        for i in range(1, 7):
            for row in (record(100+i, "P"), record(100+i, "L"),
                        dict(slot=100+i, unreadable=True),
                        dict(slot=100+i, missing=1),
                        dict(slot=100+i, missing=True, unreadable=True)):
                cur, pre, a, b = fixture()
                pre["records"][i] = row
                self.assertEqual(check(cur, pre, a, b)["status"], "inconclusive")

    def test_invalid_anchor(self):
        for change in (dict(training=True), dict(record_slot=101), dict(missing=True),
                       dict(unreadable=True), dict(observed_at=30002)):
            cur, pre, a, b = fixture()
            pre["records"][0].update(change)
            self.assertEqual(check(cur, pre, a, b)["status"], "inconclusive")

    def test_conflicting_current_evidence(self):
        for change in (dict(missing=True, unreadable=True), dict(unreadable=True),
                       record(107, "P"), record(107, "D")):
            cur, pre, a, b = fixture()
            cur["records"][0] = dict({"slot": 107}, **change)
            with self.assertRaises(ValueError):
                check(cur, pre, a, b)

    def test_non_contiguous_or_over_budget(self):
        for delta in (-1, 1):
            cur, pre, a, b = fixture()
            pre["end"] += delta
            if delta < 0:
                pre["records"].pop()
            with self.assertRaises(ValueError):
                check(cur, pre, a, b)
        with self.assertRaises(ValueError):
            check(*fixture(MAX_SLOTS))

    def test_duplicate_slots_rejected(self):
        for part in (0, 1):
            args = fixture()
            rows = args[part]["records"]
            rows[-1] = rows[-2]
            with self.assertRaises(ValueError):
                check(*args)

    def test_old_heartbeat_or_changed_owner(self):
        cur, pre, a, b = fixture()
        for change in (dict(marker_sha="d"*64), dict(last_slot=101), dict(stable=False),
                       dict(observed_at=a["observed_at"]), dict(worker="completed")):
            self.assertEqual(check(cur, pre, a, dict(b, **change))["status"], "inconclusive")
