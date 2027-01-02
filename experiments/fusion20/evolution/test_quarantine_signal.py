import unittest
from datetime import timedelta

from bench_quarantine_signal import BASE, sample, score, router_only
from quarantine_signal import assess


class TestQuarantine(unittest.TestCase):
    def setUp(self):
        self.pair = [sample(i, "recovery_required") for i in range(2)]
        self.now = self.pair[-1]["observed"]

    def test_all_pairs(self):
        self.assertEqual(score(router_only), (4, 60, 12, 180))
        self.assertEqual(score(lambda p: assess(p, now=self.now) == "review_required"),
                         (16, 0, 0, 240))

    def test_one_observation_and_release(self):
        self.assertEqual(assess([sample(0, "none"), self.pair[1]], now=self.now),
                         "check_next")
        self.assertEqual(assess([self.pair[0], sample(1, "released")], now=self.now),
                         "no_repeat")

    def test_replay_and_missing_samples(self):
        a, b = self.pair
        for rows in ([], [b], [b, a], [a, a], [a, b, b], [a, dict(b, id=12)],
                     [a, dict(b, id=True)], [a, None], [a, {}]):
            self.assertEqual(assess(rows, now=self.now), "unknown")

    def test_guards(self):
        for patch in (dict(quarantine=1), dict(quarantine=False),
                      dict(reservation_state=[]), dict(reservation_state="other"),
                      dict(observed="2026-01-01T00:05:00"), dict(observed=None)):
            a, b = self.pair
            self.assertEqual(assess([a, dict(b, **patch)], now=self.now), "unknown")

    def test_interval_and_age(self):
        for delta in (239, 240, 360, 361):
            b = BASE + timedelta(seconds=delta)
            self.pair[1]["observed"] = b.isoformat()
            for age in (-1, 0, 360, 361):
                valid = delta in (240, 360) and age in (0, 360)
                now = (b + timedelta(seconds=age)).isoformat()
                self.assertEqual(assess(self.pair, now=now),
                                 "review_required" if valid else "unknown")

    def test_missing_router_does_not_hide_quarantine(self):
        for row in self.pair:
            del row["router"]
            del row["fusion"]
        self.assertEqual(assess(self.pair, now=self.now), "review_required")
