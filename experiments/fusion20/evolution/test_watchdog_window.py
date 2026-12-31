import unittest
from datetime import timedelta
from bench_quarantine_signal import BASE, sample
from bench_watchdog_window import measure
from watchdog_window import review


def row(i, seconds, state="none", router="ready", fusion="ready"):
    return dict(sample(i, state, router, fusion),
                observed=(BASE + timedelta(seconds=seconds)).isoformat())


def run(*rows, age=0):
    return review(rows, now=(BASE + timedelta(seconds=age)).isoformat())


class Window(unittest.TestCase):
    def test_short_and_regular(self):
        full = (16, 0, 0, 240)
        self.assertEqual(measure(18), ((0, 0, 16, 240), full))
        self.assertEqual(measure(300), (full, full))

    def test_intermediate_outage(self):
        a = row(0, 0, "active_or_lock_unavailable")
        b = dict(row(1, 202, router="unavailable"), action="deferred")
        c = dict(row(2, 219.5, router="unavailable"), action="start_router")
        d = row(3, 300)
        r = run(a, b, c, d, row(4, 600), age=600)
        self.assertEqual(r["latest_signals"], ())
        self.assertEqual([p["ids"] for p in r["pairs"] if p["signals"]], [(11,12)])
        self.assertEqual(r["pairs"][1]["signals"], ("router",))
        self.assertEqual(r["pairs"][1]["seconds"], 17.5)
        self.assertTrue(r["pairs"][1]["short"])

    def test_independent_channels(self):
        a,b = [row(i, i*10, "recovery_required", "ready", "unavailable") for i in range(2)]
        self.assertEqual(run(a,b,age=10)["latest_signals"], ("quarantine","fusion"))
        del b["router"]
        self.assertEqual(run(a,b,age=10)["latest_signals"], ("quarantine","fusion"))

    def test_gap_and_replay(self):
        a = row(0, 0, "recovery_required")
        b = row(1, 10, "recovery_required")
        for bad in (a, None, {}, dict(b, id=12), dict(b, quarantine=1),
                    dict(b, observed=a["observed"]), row(1, 361, "recovery_required")):
            result = run(a,bad,age=361)
            self.assertTrue(result["recheck"])
            self.assertIsNone(result["latest_signals"])
            self.assertFalse(result["pairs"])

    def test_later_evidence_after_gap(self):
        a,b = [row(i, i*10, "recovery_required") for i in (3,4)]
        r = run(row(0,0), a,b,age=40)
        self.assertEqual(r["pairs"][-1]["signals"], ("quarantine",))
        self.assertEqual(r["latest_signals"], ("quarantine",))
        self.assertIsNone(run(a,b,row(8,50),age=50)["latest_signals"])
        self.assertTrue(r["recheck"])

    def test_boundary_and_age(self):
        a,b = [row(i, i*360, "recovery_required") for i in range(2)]
        self.assertEqual(run(a,b,age=720)["latest_signals"], ("quarantine",))
        for age in (359,721):
            self.assertIsNone(run(a,b,age=age)["latest_signals"])
        self.assertTrue(run(a)["recheck"])

    def test_single_critical_reading(self):
        r = run(row(0,0),row(1,18,"recovery_required"),age=18)
        self.assertEqual(r["latest_signals"], ())
        self.assertTrue(r["recheck"])
