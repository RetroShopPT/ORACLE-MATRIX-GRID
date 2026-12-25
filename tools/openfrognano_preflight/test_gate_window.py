import unittest
from gate_window import await_window


class FakeClock:
    def __init__(self):
        self.now = 0
    def clock(self):
        return self.now
    def sleep(self, seconds):
        self.now += seconds


class WindowTests(unittest.TestCase):
    def test_transient_window_baseline_vs_candidate(self):
        timer = FakeClock()
        trace = []
        def gate():
            trace.append(timer.now)
            return timer.now >= 16
        baseline = gate()
        trace.clear()
        candidate = await_window(gate, lambda: False, 32, 8,
                                 timer.clock, timer.sleep)
        self.assertFalse(baseline)
        self.assertTrue(candidate)
        self.assertEqual(trace, [0, 8, 16])
        print("synthetic opportunity trace: single probe=0/1, bounded window=1/1")
    def test_permanent_busy_is_bounded(self):
        timer = FakeClock()
        trace = []
        def gate():
            trace.append(timer.now)
            return False
        self.assertFalse(await_window(gate, lambda: False, 19, 8,
                                      timer.clock, timer.sleep))
        self.assertEqual(trace, [0, 8, 16])
        self.assertEqual(timer.now, 19)
    def test_pause_and_expiry_fail_closed(self):
        timer = FakeClock()
        self.assertFalse(await_window(lambda: True, lambda: True, 20, 8,
                                      timer.clock, timer.sleep))
        self.assertEqual(timer.now, 0)
        def slow_gate():
            timer.now = 30
            return True
        self.assertFalse(await_window(slow_gate, lambda: False, 20, 8,
                                      timer.clock, timer.sleep))
        self.assertFalse(await_window(lambda: False, lambda: timer.now >= 38,
                                      30, 8, timer.clock, timer.sleep))
        self.assertEqual(timer.now, 38)
    def test_stop_after_positive_observation(self):
        timer = FakeClock()
        calls = iter((False, True))
        self.assertFalse(await_window(lambda: True, lambda: next(calls),
                                      20, 8, timer.clock, timer.sleep))


if __name__ == "__main__":
    unittest.main()
