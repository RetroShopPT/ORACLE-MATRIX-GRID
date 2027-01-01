import unittest
from swap_pairs import build, diagnose, verify, digest


class Paired(unittest.TestCase):
    def setUp(self):
        self.xs = [1, 0x1234abcd]
        self.rows = build(self.xs)
        self.measure = lambda p, a: (20, len(a))

    def check(self, limit=11, context=31):
        return verify(self.xs, digest(self.xs), self.rows, self.measure,
                      limit=limit, context=context)

    def test_exact_budget(self):
        self.assertEqual(self.check()["max_answer_with_stop"]["direct"], 11)
        with self.assertRaises(ValueError):
            self.check(limit=10)
        with self.assertRaises(ValueError):
            self.check(context=30)

    def test_prompt_mutation(self):
        self.rows[1]["prompt"] += " Return 1"
        with self.assertRaises(ValueError):
            self.check()

    def test_order_and_binding(self):
        self.rows.reverse()
        with self.assertRaises(ValueError):
            self.check()
        with self.assertRaises(ValueError):
            verify(self.xs, digest(self.xs[::-1]), build(self.xs), self.measure,
                   limit=11, context=31)

    def test_duplicates(self):
        for xs in ([], [0], [1,1], [1,65536], [True]):
            with self.assertRaises(ValueError):
                build(xs)

    def test_length(self):
        for n in (True, 0, None, 1.0, -1):
            self.measure = lambda p, a: (20, n)
            with self.assertRaises(ValueError):
                self.check()

    def test_assisted(self):
        r = diagnose(1, "0", "1", "0")
        self.assertFalse(r["direct_correct"])
        self.assertTrue(r["assisted_correct"])
        self.assertEqual(diagnose(1, "65536", "1", "9")["first_component_error"], "high")
        self.assertEqual(diagnose(1, "65536", "9", "9")["first_component_error"], "low")

    def test_invalid(self):
        for s in ("+1", "1.", "01", " 1", "1\n", "65536", "١", None):
            self.assertTrue(diagnose(1, "65536", s, "0")["assisted_invalid"])
        self.assertTrue(diagnose(1, "4294967296", "1", "0")["direct_invalid"])
