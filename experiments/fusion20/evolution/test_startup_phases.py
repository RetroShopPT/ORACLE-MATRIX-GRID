import unittest

from bench_startup_phases import baseline, measure, windows
from startup_phases import phases


class TestPhases(unittest.TestCase):
    def setUp(self):
        self.rows = [(30, "start", 0), (50, "loading", 0),
                     (330, "ready", 300), (490, "chat", 200)]

    def test_matrix(self):
        self.assertEqual(len({tuple(w[1]) for w in windows()}), 576)
        self.assertEqual(measure(baseline), (576, 576, 0, 0))
        self.assertEqual(measure(phases), (576, 576, 576, 576))

    def test_bins_and_repeated_ready(self):
        a, b, c, d = self.rows
        sample = [(0, "gpu_timeout", 0), a, (31, "gpu_timeout", 0),
                  b, (70, "gpu_timeout", 0), c, (350, "gpu_timeout", 0),
                  (410, "ready", 380), (450, "gpu_timeout", 0), d]
        self.assertEqual(phases(500, sample), (300, 20, 280, (1, 2, 2)))

    def test_observed_span_is_not_reported_duration(self):
        self.rows[2] = (330, "ready", 290)
        self.assertEqual(phases(500, self.rows), (290, 20, 280, (0, 0, 0)))

    def test_missing_ambiguous_failed(self):
        a, b, c, d = self.rows
        for rows in ([a, c, d], [b, a, c, d], [a, b, c], [a, b, d],
                     [a, b, c, (480, "chat", 503)], [a, b, c, d, (491, "gpu_timeout", 0)],
                     [a, b, c, (400, "ready", 300), d], [a, c, (400, "loading", 0), d]):
            self.assertIsNone(phases(500, rows))
        for kind in ("start", "loading", "other", "chat", "ready"):
            self.assertIsNone(phases(500, [a, b, (70, kind, 0), c, d]))

    def test_boundaries(self):
        for row in (None, {}, (12,), (30, "gpu_timeout", 0),
                    (31, "gpu_timeout", True), (31, "gpu_timeout", 1),
                    (31.0, "gpu_timeout", 0), (31, [], 0)):
            self.assertIsNone(phases(500, self.rows[:1] + [row] + self.rows[1:]))
        self.assertIsNone(phases(489, self.rows))
        self.assertIsNone(phases(True, self.rows))
        self.assertIsNone(phases(500, None))
        extra = [(i, "gpu_timeout", 0) for i in range(60, 121)]
        self.assertIsNone(phases(500, self.rows[:2] + extra + self.rows[2:]))
        self.assertEqual(phases(500, self.rows[:2] + extra[:-1] + self.rows[2:])[3],
                         (0, 60, 0))

    def test_waiting_error_is_not_an_http_result(self):
        a, b, c, d = self.rows
        error = (40, "waiting_error", 0)
        self.assertEqual(phases(500, [a, error, b, c, d])[0], 300)
        for rows in ([a, error, (45, "waiting_error", 0), b, c, d],
                     [a, b, (70, "waiting_error", 0), c, d],
                     [a, error, b, c, (490, "chat", 503)]):
            self.assertIsNone(phases(500, rows))
