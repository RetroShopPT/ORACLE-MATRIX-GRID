import unittest

from bench_startup_window import additive, cases, score
from startup_window import startup_ms


class StartupWindowTests(unittest.TestCase):
    def setUp(self):
        self.one = [[10, "start", 0], [600, "ready", 580], [900, "chat", 200]]

    def test_synthetic_matrix(self):
        self.assertEqual(len(set(repr(x) for x in cases())), 144)
        self.assertEqual(score(additive), dict(n=144, exact=48, overcount=96,
                                              exceeds_request=64))
        self.assertEqual(score(startup_ms), dict(n=144, exact=144, overcount=0,
                                                exceeds_request=0))

    def test_repeat_is_not_additive(self):
        start, first, end = self.one
        for skew in (-10, 0, 10):
            data = [start, first, [740, "ready", 720 + skew], end]
            self.assertEqual(startup_ms(1000, data), 580)
        for skew in (-11, 11):
            self.assertIsNone(startup_ms(1000, [start, first, [740, "ready", 720 + skew], end]))

    def test_uncertain_window(self):
        a, b, c = self.one
        for events in ([], [a, c], [b, c], [a, b], [a, b, c, c], [a, a, b, c],
                       [a, b, b, c], [a, [500, "start", 0], b, c],
                       [a, [500, "other", 0], b, c], [a, b, [850, "chat", 200], c],
                       [a, b, [800, "ready", 775], [810, "ready", 790], c],
                       [a, b, [900, "chat", 503]], [a, c, b], [a, b, [1001, "chat", 200]]):
            self.assertIsNone(startup_ms(1000, events), events)

    def test_clock_and_rounding(self):
        a, b, c = self.one
        for value in (0, -1, 339, 596, 2000):
            self.assertIsNone(startup_ms(1000, [a, [600, "ready", value], c]))
        for value in (340, 595):
            self.assertEqual(startup_ms(1000, [a, [600, "ready", value], c]), value)
        self.assertIsNone(startup_ms(1000, [a, b, [601, "ready", 579], c]))
        self.assertEqual(startup_ms(900, self.one), 580)
        self.assertIsNone(startup_ms(899, self.one))

    def test_strict_input(self):
        for bad in (None, {}, "0", (), True, False, float("nan"), 1.0, -1):
            self.assertIsNone(startup_ms(bad, self.one))
            self.assertIsNone(startup_ms(1000, bad))
            self.assertIsNone(startup_ms(1000, [self.one[0], bad, self.one[-1]]))
            for col in range(3):
                row = self.one[1].copy()
                row[col] = bad
                self.assertIsNone(startup_ms(1000, [self.one[0], row, self.one[-1]]))

    def test_new_scale_and_offset(self):
        self.assertEqual(startup_ms(30500, ((0, "start", 0), (28200, "ready", 28130),
                                            (29404, "ready", 29330), (30000, "chat", 200))), 28130)

