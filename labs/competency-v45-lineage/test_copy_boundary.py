import unittest
from copy_boundary import compare, controls


class CopyControl(unittest.TestCase):
    def setUp(self):
        self.rows = controls(range(8), ())
        self.calls = []

    def fixture(self, variant, mode, prompts):
        self.calls.append((variant, mode))
        return ([{"text": p.split()[-1], "complete": mode == "dual"} for p in prompts],
                {"total_ms": 5, "first_step_ms": 1})

    def test_paired(self):
        out = compare(self.rows, self.fixture, lambda: None)
        self.assertEqual(self.calls[:4], self.calls[4:][::-1])
        for v in out.values():
            self.assertEqual(v["changes"], {"gain": 8})
            self.assertEqual(v["original"]["counts"], {"incomplete": 8})
            self.assertEqual(v["dual"]["counts"], {"exact": 8})
        self.assertNotIn("prompt", str(out))

    def test_exclude(self):
        for inputs in ([True], [-1], [2**32], [1, 1], [0, 3]):
            with self.assertRaises(ValueError):
                controls(inputs, [3])

    def test_wrong_and_loss(self):
        def gen(v, m, prompts):
            items, cost = self.fixture(v, "dual", prompts)
            if m == "dual":
                items[0]["text"] += " "
            return items, cost
        for v in compare(self.rows, gen, lambda: None).values():
            self.assertEqual(v["changes"], {"loss": 2, "same": 6})
            self.assertEqual(v["dual"]["counts"]["wrong"], 2)

    def test_structure(self):
        for rows in (self.rows[:4], self.rows + self.rows, self.rows[::-1][:-1]):
            with self.assertRaises(ValueError):
                compare(rows, self.fail, self.fail)
        self.rows[0]["prompt"] += "!"
        with self.assertRaises(ValueError):
            compare(self.rows, self.fail, self.fail)

    def test_aborted(self):
        def stop():
            if self.calls:
                raise RuntimeError("pause")
        with self.assertRaisesRegex(RuntimeError, "pause"):
            compare(self.rows, self.fixture, stop)
        self.assertEqual(len(self.calls), 1)


class StopModes(unittest.TestCase):
    def test_per_call(self):
        from copy_boundary import stop_ids
        orig = [10]
        self.assertEqual(stop_ids("dual", orig, 11, {11}), [10, 11])
        self.assertEqual(stop_ids("original", orig, 11, {11}), [10])
        self.assertEqual(orig, [10])
        for arg in (("bad", orig, 11, {11}), ("dual", orig, 10, {10}),
                    ("dual", orig, 12, {11}), ("dual", [], 11, {11}),
                    ("dual", [True], 11, {11})):
            with self.assertRaises(ValueError):
                stop_ids(*arg)
