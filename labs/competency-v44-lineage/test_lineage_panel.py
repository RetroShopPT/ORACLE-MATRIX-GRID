import copy
import unittest
from lineage_panel import digest, repair


def key(r):
    return "m68k", str(r["op"]), r["x"] % 256


def rows(start):
    return [dict(op=i // 10, x=start+i % 10) for i in range(100)]


def batch(offset):
    src = rows(offset)
    return {s: [dict(r, split=s) for r in src[a:b]]
            for s, a, b in (("train", 0, 80), ("validation", 80, 90), ("test", 90, 100))}


class Panel(unittest.TestCase):
    def setUp(self):
        self.b = [batch(i) for i in (40, 50, 60)]
        self.p = rows(0)
        self.args = dict(expected=digest(self.p), controls=rows(10)+rows(20),
                         reserve=rows(30), operand_key=key)
        self.freeze()

    def freeze(self):
        self.args["manifest"] = list(map(digest, self.b))

    def run_panel(self):
        return repair(self.p, self.b, **self.args)

    def test_clean(self):
        self.assertEqual(self.run_panel()[0], self.p)

    def test_parent_aliases(self):
        for split, idx in (("train", 3), ("validation", 84), ("test", 95)):
            self.b[1][split][idx % 10 if idx >= 80 else idx]["x"] = 256+idx % 10
        self.b[2]["train"][3]["x"] = 515
        self.freeze()
        original = copy.deepcopy(self.p)
        out, info = self.run_panel()
        self.assertEqual(self.p, original)
        self.assertEqual(info["replaced"], [3, 84, 95])
        self.assertEqual(info["retained"], 97)
        self.assertEqual(info["hits"][0]["train"], 0)
        self.assertEqual(info["hits"][2]["train"], 1)
        self.assertEqual([i for i in range(100) if out[i] != original[i]], [3, 84, 95])
        self.assertEqual(out[3]["x"], 30)
        self.assertFalse(info["admitted"])

    def test_every_position(self):
        for i in range(100):
            part, idx = (("train", i) if i < 80 else ("validation", i - 80)
                         if i < 90 else ("test", i - 90))
            for shift in (0, 256, 2**32-256):
                self.b[2] = batch(60)
                self.b[2][part][idx]["x"] = shift + i % 10
                self.freeze()
                out, info = self.run_panel()
                self.assertEqual(info["replaced"], [i])
                self.assertEqual(info["retained"], 99)
                self.assertEqual(out[i]["op"], i // 10)

    def test_exhausted(self):
        self.b[2]["test"][0]["x"] = 0
        self.freeze()
        self.args["reserve"] = rows(40)
        self.assertRaises(ValueError, self.run_panel)

    def test_chain(self):
        self.b.reverse()
        self.assertRaises(ValueError, self.run_panel)
        self.b.pop()
        self.assertRaises(ValueError, self.run_panel)

    def test_split(self):
        self.b[1]["train"].pop()
        self.freeze()
        self.assertRaises(ValueError, self.run_panel)

    def test_unknown(self):
        self.args["operand_key"] = lambda row: None
        self.assertRaises(ValueError, self.run_panel)

    def test_duplicate(self):
        self.p[0] = self.p[1]
        self.args["expected"] = digest(self.p)
        self.assertRaises(ValueError, self.run_panel)

    def test_fingerprint(self):
        self.p.reverse()
        self.assertRaises(ValueError, self.run_panel)

    def test_previous_panel(self):
        self.args["controls"][0] = self.p[0]
        self.assertRaises(ValueError, self.run_panel)


if __name__ == "__main__":
    unittest.main()
