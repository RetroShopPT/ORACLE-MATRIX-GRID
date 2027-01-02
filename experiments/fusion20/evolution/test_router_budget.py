import unittest

from bench_router_budget import baseline, measure, replay
from router_budget import diagnose


class RouterBudgetTests(unittest.TestCase):
    def test_paired(self):
        self.assertEqual(measure(baseline)["explicit"], 0)
        self.assertEqual(measure(diagnose)["explicit"], 100)
        for latency in range(6000, 8000, 20):
            old = replay(baseline, latency)
            new = replay(diagnose, latency)
            self.assertEqual([x[0] for x in old[2]], [x[0] for x in new[2]])
            self.assertEqual(new[0][-2].state, "unknown")
            self.assertEqual(new[0][-1].state, "ready")
            self.assertLessEqual(sum(t for _, t in new[2]), 30000)

    def test_inventory_succeeds(self):
        for delay in (1, 4999):
            for latency in (0, 4900, 5000, 7500):
                for status in ("ready", "ollama_unavailable", None):
                    args = dict(inventory=delay, status=status)
                    self.assertEqual(replay(baseline, latency, **args),
                                     replay(diagnose, latency, **args))

    def test_budget_boundary(self):
        for latency in (4999, 5000, 7999, 8000, 30000):
            events, explicit, calls, elapsed = replay(diagnose, latency)
            self.assertEqual(explicit, latency < 8000)
            self.assertNotIn("psB", dict(calls))
            self.assertEqual(events[-1].elapsed_ns, elapsed * 1_000_000)
            self.assertEqual(events[-1].signal, "fusion")
            self.assertEqual(elapsed, 5003 + min(latency, 8000))

    def test_no_false_backend_diagnosis(self):
        for status in ("ready", "unavailable", None, "refused", 1):
            self.assertFalse(replay(diagnose, 7000, status=status)[1])

    def test_other_failures_never_borrow(self):
        for key, exc in (("tagsA", TimeoutError), ("psB", TimeoutError),
                         ("tagsB", ConnectionRefusedError), ("tagsB", ValueError),
                         ("router", TimeoutError)):
            budgets = {}

            def read(name, ms):
                budgets[name] = ms
                if name == key:
                    raise exc
                return {"models": []}

            self.assertFalse(diagnose(read)[1])
            self.assertEqual(budgets["router"], 5000)
            self.assertEqual(budgets["fusion"], 5000)

    def test_no_state_leak(self):
        self.assertTrue(replay(diagnose, 7000)[1])
        self.assertFalse(replay(diagnose, 7000, inventory=0)[1])
