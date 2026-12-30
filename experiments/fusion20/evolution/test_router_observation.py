import unittest

from bench_router_observation import SIGNALS, replay
from router_observation import Observation, observe


class RouterObservationTests(unittest.TestCase):
    def probe(self, overrides, *, early=True, sink=None):
        calls = []
        alerts = []

        def read(key):
            calls.append(key)
            value = overrides.get(key, {"status": "ready", "models": []})
            if isinstance(value, BaseException):
                raise value
            return value

        records, delivered = observe(
            read, early=early, clock=lambda: len(calls) * 3,
            notify=sink if sink is not None else alerts.append)
        return calls, alerts, delivered, {r.signal: r.state for r in records}

    def test_reference_order_and_same_result(self):
        fault = {"router": ConnectionRefusedError("private")}
        ref = self.probe(fault, early=False)
        new = self.probe(fault)
        self.assertEqual(ref[0], list(SIGNALS))
        self.assertEqual(new[0], ["router", *SIGNALS[:4], "fusion"])
        self.assertEqual(ref[1], [Observation("router", "refused", 15)])
        self.assertEqual(new[1], [Observation("router", "refused", 3)])
        self.assertTrue(new[2])
        self.assertEqual(ref[3], new[3])

    def test_no_guessing_refusal(self):
        for result in (TimeoutError(), ValueError(), OSError(), {}, [], None,
                       {"status": "offline"}, {"status": "ready"}):
            with self.subTest(result=result):
                calls, alerts, sent, _ = self.probe({"router": result})
                self.assertEqual(alerts, [])
                self.assertFalse(sent)
                self.assertEqual(len(calls), 6)

    def test_unrelated_refusal(self):
        for key in set(SIGNALS) - {"router"}:
            _, alerts, sent, states = self.probe({key: ConnectionRefusedError()})
            self.assertFalse(sent)
            self.assertFalse(alerts)
            self.assertEqual(states[key], "refused")

    def test_unknown_is_not_empty(self):
        for value in (None, {}, "", 0, [None], [{}], [{"name": " "}]):
            _, _, _, states = self.probe({"psB": {"models": value}})
            self.assertEqual(states["psB"], "unknown")
            self.assertEqual(states["psA"], "empty")

    def test_preserve_short_circuit(self):
        for early in (False, True):
            calls, _, _, states = self.probe({"tagsA": TimeoutError()}, early=early)
            self.assertNotIn("psA", calls)
            self.assertEqual(states["tagsA"], "unknown")
            self.assertEqual(states["psB"], "empty")
            self.assertEqual(states["fusion"], "ready")

    def test_freshness_and_privacy(self):
        result = self.probe({"psA": {"models": [{"name": "private"}]}})
        self.assertEqual(result[3]["psA"], "nonempty")
        self.assertNotIn("private", repr(result))
        self.assertEqual(self.probe({})[3]["psA"], "empty")

    def test_sink_error_and_no_retry(self):
        attempts = []

        def sink(event):
            attempts.append(event)
            raise RuntimeError

        calls, _, sent, states = self.probe({"router": ConnectionRefusedError()}, sink=sink)
        self.assertEqual(len(attempts), 1)
        self.assertFalse(sent)
        self.assertEqual(len(calls), 6)
        self.assertEqual(states["fusion"], "ready")

    def test_cancellation(self):
        with self.assertRaises(KeyboardInterrupt):
            self.probe({"router": KeyboardInterrupt()})

    def test_independent_timing_vectors(self):
        for vector in ((0, 0, 0, 0, 0, 0), (3, 90, 2, 1, 7, 3),
                       (80, 0, 121, 555, 98, 1), (0, 2, 1, 2, 900, 501)):
            times = dict(zip(SIGNALS, vector))
            self.assertEqual(replay(times, False), (sum(vector[:5]), sum(vector)))
            self.assertEqual(replay(times, True), (vector[4], sum(vector)))


if __name__ == "__main__":
    unittest.main()
