import unittest

from bench_ext_text import loose, measure, universe
from ext_text import score


class TextContract(unittest.TestCase):
    def test_numeric_controls(self):
        for x, word in universe():
            byte = x & 255
            sign = byte >> 7
            signed = byte - 256 * sign
            row = [byte, sign, signed, word]
            for i, field in enumerate(("byte", "sign", "signed", "word")):
                values = row.copy()
                values[i] += 1
                self.assertEqual(score(x, word, "steps", " ".join(map(str, values))),
                                 (i != 3, field))

    def test_modes_are_not_inferred(self):
        self.assertEqual(score(128, 65408, "direct", "65408"), (True, "unobserved"))
        self.assertEqual(score(128, 65408, "steps", "65408"), (False, "format"))
        self.assertEqual(score(128, 65408, "direct", "128 1 -128 65408"), (False, "format"))
        self.assertEqual(score(128, 65408, "steps", "128 0 128 65408"), (True, "sign"))
        self.assertEqual(score(128, 65408, "direct", "-128"), (False, "unobserved"))

    def test_invalid_framing(self):
        for reply in ("", " ", "0 ", " 0", "00", "-0", "0.", "０", "0\x00",
                      "0\n", "0\r", "0\u202e", "0" * 10000, None, False, 0):
            self.assertEqual(score(0, 0, "direct", reply), (False, "format"))
        for separator in ("\n", "  ", "\t", "\r", "\u00a0", ","):
            self.assertEqual(score(0, 0, "steps", separator.join(["0"] * 4)),
                             (False, "format"))

    def test_bound(self):
        self.assertEqual(score(0, 0, "steps", " ".join(["-9999999999"] * 4)),
                         (False, "byte"))
        self.assertEqual(score(0, 0, "direct", "10000000000"), (False, "format"))

    def test_bad_evidence_precedes_format(self):
        for args in [(0, 1, "direct"), (True, 1, "steps"), (0, 0, "guess"),
                     (0, False, "steps"), (0, 0, None)]:
            with self.assertRaises(ValueError):
                score(*args, "")

    def test_replay(self):
        before = measure(universe(), loose)
        after = measure(universe(), score)
        self.assertEqual(before["invalid_exact"], 4096)
        self.assertEqual(after["invalid_exact"], 0)
        self.assertEqual(after["invalid_format"], 4096)
        for result in (before, after):
            self.assertEqual(result["clean_exact"], 512)
            self.assertEqual(result["masked"], 768)
            self.assertEqual(result["mutated_format"], 0)
