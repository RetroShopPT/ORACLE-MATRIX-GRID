import unittest
from bench_generate_outcome import measure
from generate_outcome import classify


class GenerateTest(unittest.TestCase):
    def setUp(self):
        self.rows = [(10, "start"), (50, "loading"), (100, "closed"), (110, "failed")]

    def read(self, rows, status=499):
        return classify(rows, status, complete=True, isolated=True)

    def test_limit_has_no_ready_time(self):
        self.assertEqual(self.read(self.rows), ("closed_before_ready", 50, None))

    def test_no_inference_from_http_alone(self):
        for status in (200, 500, 503, "499", 499.0, False):
            self.assertIsNone(self.read(self.rows, status))
        for index in range(len(self.rows)):
            self.assertIsNone(self.read(self.rows[:index] + self.rows[index + 1:]))

    def test_failure_after_ready(self):
        rows = self.rows[:2] + [(55, "ready"), (63, "ready")]
        self.assertEqual(self.read(rows, 500), ("ready_http_500", 5, 45))
        self.assertEqual(self.read(rows, 200), ("ready_http_200", 5, 45))
        self.assertIsNone(self.read(rows, 499))

    def test_ambiguous_window(self):
        for flag in (None, False, 1, "true"):
            self.assertIsNone(classify(self.rows, 499, complete=flag, isolated=True))
            self.assertIsNone(classify(self.rows, 499, complete=True, isolated=flag))
        for kind in ("start", "ready", "loading", "failed", "closed", "waiting_error"):
            self.assertIsNone(self.read(self.rows[:2] + [(75, kind)] + self.rows[2:]))

    def test_order_and_schema(self):
        for event in [(10, "loading"), (9, "loading"), (True, "loading"),
                      (50, None), (50.0, "loading"), None, (50, "loading", 0)]:
            self.assertIsNone(self.read(self.rows[:1] + [event] + self.rows[2:]))
        self.assertIsNone(self.read(self.rows[::-1]))
        self.assertIsNone(self.read(self.rows * 2))
        self.assertIsNone(self.read([self.rows[0], (20, "waiting_error"), self.rows[1]]))

    def test_synthetic_windows(self):
        self.assertEqual(measure(), (432, 432, 144, 144))
