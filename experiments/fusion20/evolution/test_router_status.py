import unittest
from datetime import timedelta
from bench_quarantine_signal import BASE, sample
from bench_router_status import measure
from watchdog_window import review


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = [dict(sample(i, "none", "ollama_unavailable"),
                               action="observe", http=200) for i in range(2)]
        self.now = self.b["observed"]

    def test_paired_grid(self):
        self.assertEqual(measure(), (256, 0, 0, 1344))

    def test_short(self):
        second = dict(self.b, observed=(BASE + timedelta(seconds=17)).isoformat())
        r = review([self.a, second], now=self.now)
        self.assertEqual(r["latest_signals"], ("router",))
        self.assertTrue(r["pairs"][0]["short"])
        self.assertTrue(r["recheck"])

    def test_incomplete(self):
        for changed in (dict(self.b, id=13), self.a, None, dict(self.b, quarantine=True)):
            r = review([self.a, changed], now=self.now)
            self.assertIsNone(r["latest_signals"])
            self.assertTrue(r["recheck"])

    def test_other_status(self):
        for status in ("new_curriculum_required", "TimeoutError", "awaiting_download",
                       {}, [], False, "OLLAMA_UNAVAILABLE", "ready"):
            row = dict(self.b, router=status, fusion="ollama_unavailable")
            old = dict(self.a, fusion="ollama_unavailable")
            r = review([old, row], now=self.now)
            self.assertEqual(r["latest_signals"], ())

    def test_stale(self):
        now = (BASE + timedelta(seconds=661)).isoformat()
        r = review([self.a, self.b], now=now)
        self.assertIsNone(r["latest_signals"])
        self.assertEqual(r["pairs"][0]["signals"], ("router",))

    def test_no_bridge(self):
        middle = dict(self.b, router="ready")
        third = sample(2, "none", "unavailable")
        r = review([self.a, middle, third], now=third["observed"])
        self.assertEqual([p["signals"] for p in r["pairs"]], [(), ()])
