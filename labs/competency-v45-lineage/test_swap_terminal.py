import unittest
from swap_pairs import build
from swap_terminal import score_triplet


class Terminal(unittest.TestCase):
    def setUp(self):
        self.x = 0x00020003
        self.rows = [(r["prompt"], tuple(map(int, r["answer"]))+(10,))
                     for r in build([self.x])]

    def score(self, evidence):
        return score_triplet(self.x, self.rows, eos=[10], pad=10, specials=[10, 11],
                             decode=lambda ids: "".join(map(str, ids)), evidence=evidence)

    def test_incomplete_even_when_text_matches(self):
        for index, name in enumerate(("direct", "low", "high")):
            def fixture(tokens, eos, pad, budget, specials, decode):
                self.assertEqual((eos, pad, budget, specials), ((10,), 10, 16, (10, 11)))
                return dict(text=decode(tokens[:-1]), complete=tokens != self.rows[index][1]), len(tokens)
            result = self.score(fixture)
            self.assertEqual(result["incomplete"], [name])
            self.assertEqual(result["direct_correct"], index != 0)
            self.assertEqual(result["assisted_correct"], index == 0)
            self.assertNotIn("text", result)

    def test_require_matched_prompt_order_and_size(self):
        self.rows.reverse()
        with self.assertRaises(ValueError):
            self.score(self.fail)
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.score(self.fail)

    def test_reject_ambiguous_evidence(self):
        for flag in (1, "true", None):
            with self.assertRaises(ValueError):
                self.score(lambda *args: (dict(text="3", complete=flag), 1))

    def test_generation_failure_propagates(self):
        def error(*args):
            raise ValueError("invalid generation length")
        with self.assertRaisesRegex(ValueError, "generation length"):
            self.score(error)

    def test_wrong_number_is_complete(self):
        self.rows[2] = self.rows[2][0], (7, 10)
        out = self.score(lambda ids, *args: (dict(text=args[-1](ids[:-1]), complete=True), len(ids)))
        self.assertTrue(out["direct_correct"])
        self.assertFalse(out["assisted_correct"])
        self.assertFalse(out["assisted_invalid"])
        self.assertEqual(out["first_component_error"], "high")
