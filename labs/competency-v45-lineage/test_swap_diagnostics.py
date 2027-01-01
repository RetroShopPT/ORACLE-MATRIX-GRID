import unittest
from collections import Counter
from swap_diagnostics import classify
from swap_pairs import build
from swap_paired_run import triplet


class Triage(unittest.TestCase):
    def test_examples(self):
        for text, done, reason in [
            ("0", False, "incomplete"), ("0", True, "exact"), ("00", True, "format"),
            ("1", True, "wrong_number"), ("65536", True, "overflow"),
            ("9"*5000, True, "overflow"), ("1\n", True, "format"),
            ("-1", True, "format"), ("０", True, "format"), ("", True, "format")
        ]:
            with self.subTest(reason=reason):
                self.assertEqual(classify(dict(text=text, complete=done), "0", 16), reason)

    def test_invalid(self):
        for target, width in [("01", 16), ("0", 8), ("4294967296", 32)]:
            with self.assertRaises(ValueError):
                classify(dict(text="0", complete=True), target, width)
        for txt, done in [("0", 1), (0, True)]:
            with self.assertRaises(ValueError):
                classify(dict(text=txt, complete=done), "0", 16)

    def test_differential(self):
        counts = Counter()
        for x in range(1, 257):
            rows = build([x])
            for i, row in enumerate(rows):
                bits = 32 if i == 0 else 16
                t = row["answer"]
                for s, done in [(t, True), (t, False), (t+" ", True),
                                (str(int(t)^1), True), (str(1<<bits), True)]:
                    tagged = [("baseline", r["prompt"], dict(text=r["answer"], complete=True))
                              for r in rows]
                    e = dict(text=s, complete=done)
                    tagged[i] = ("baseline", row["prompt"], e)
                    result = triplet(x, "baseline", tagged)
                    route = "direct" if i == 0 else "assisted"
                    label = classify(e, t, bits)
                    counts[label] += 1
                    self.assertEqual(result[route+"_correct"], label == "exact")
                    self.assertEqual(result[route+"_invalid"], label not in ("exact", "wrong_number"))
                    self.assertEqual(result["incomplete"], [] if done else [row["mode"]])
                    first = row["mode"] if i and label != "exact" else None
                    self.assertEqual(result["first_component_error"], first)
        self.assertEqual(counts, {k: 768 for k in
            ("incomplete", "format", "wrong_number", "overflow", "exact")})
