import json
import unittest

from bench_task_evidence import INSTANCE, baseline, cases, event, make_case, replay, score
from task_evidence import review_task


class TaskEvidenceTests(unittest.TestCase):
    def test_paired(self):
        self.assertEqual(score(baseline), dict(total=22, correct=13, wrong=0, missed=9, unsafe=0))
        self.assertEqual(score(review_task), dict(total=22, correct=22, wrong=0, missed=0, unsafe=0))
        for events, _ in cases():
            report = replay(review_task, events)
            self.assertNotIn(INSTANCE, json.dumps(report))
            self.assertLessEqual(replay(baseline, events).items(), report.items())

    def unknown(self, events):
        report = replay(review_task, events)
        self.assertEqual((report["launch"], report["task_evidence"]), ("unknown", "unknown"))

    def test_clock_is_not_cause(self):
        for events in (None, [], [event(100, 30000)]):
            self.unknown(events)
            self.assertTrue(replay(review_task, events)["limit_in_window"])
        out = replay(review_task, [event(110, 29999), event(100, 30000)])
        self.assertEqual(out["launch"], "on_demand")
        self.assertEqual(out["task_evidence"], "unknown")

    def test_missing_session_is_not_a_termination(self):
        self.unknown([event(100, 30000), event(332, 31201)])
        out = replay(review_task, [event(119, 29999), event(100, 30000), event(111, 31201)])
        self.assertEqual(out["task_evidence"], "unspecified")
        self.assertFalse(out["cause_proven"])

    def test_identity_conflicts(self):
        for key in ("00000000-0000-0000-0000-000000000000", "a"+INSTANCE[1:], None, 42):
            self.unknown([event(100, 30000), event(329, 31210, instance=key)])
        self.unknown([event(100, 30000), event(329, 31210, extra=True)])
        self.unknown([event(100, 30000), event(111, 31202), event(330, 31201)])

    def test_wrong_times_and_types(self):
        for t in (None, False, float("nan"), float("inf"), "30000", 29999, 30001):
            self.unknown([event(100, t), event(329, 31210)])
        for code in (True, 329.0, "329", [], 999):
            self.unknown([event(100, 30000), event(code, 31210)])
        for bad in ((), {}, [None], [event(100, 30000)]*100):
            self.unknown(bad)

    def test_boundaries(self):
        for t in (31100, 31199, 31401):
            self.unknown([event(100, 30000), event(329, t)])
        for t in (31200, 31400):
            out = replay(review_task, [event(100, 30000), event(329, t)])
            self.assertEqual(out["task_evidence"], "timeout_event")

    def test_fractional_start_is_not_rounded_down_for_timeout(self):
        self.unknown([event(100, 30000.5), event(329, 31200)])
        out = replay(review_task, [event(100, 30000.5), event(329, 31200.5)])
        self.assertEqual(out["task_evidence"], "timeout_event")

    def test_no_override_of_gap_requirements(self):
        for index in range(8):
            flags = [True]*8
            flags[index] = False
            args, rows = make_case(flags)
            result = review_task(*args, watchdog=rows, events=next(cases())[0],
                                 task_start=30000, limit_seconds=1200,
                                 budget_seconds=280, worker_max_age=120)
            self.assertEqual(result["task_evidence"], "unknown")
            self.assertFalse(result["automatic_recovery_allowed"])
