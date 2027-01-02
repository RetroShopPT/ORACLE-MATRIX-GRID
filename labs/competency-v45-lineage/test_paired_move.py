import unittest

from move_word import panel
from paired_move import predict, prompts, score, unsigned


class Paired(unittest.TestCase):
    def test_domain(self):
        for bits in (16, 32):
            self.assertEqual(unsigned(str(2**bits - 1), bits), 2**bits - 1)
            for x in (True, 1, None, "1 2", "1.0", "＋1", "-1", "٣", "0x1",
                      "1e2", "1\n2", str(2**bits), "0"*10000):
                self.assertIsNone(unsigned(x, bits))

    def test_all_pairs(self):
        cases = sum(panel([]), ())
        rows = [predict(x, y, (str((x & ~65535) | (y & 65535)), str(x >> 16),
                               str(y & 65535))) for x, y in cases]
        results = score(cases, rows)
        self.assertEqual((results["direct"], results["assisted"]), (24, 24))
        self.assertEqual((results["wins"], results["losses"]), (0, 0))

    def test_cancelled_gains(self):
        rows = [predict(0, 1, ("0", "0", "1")), predict(1, 2, ("2", "1", "2"))]
        out = score([(0, 1), (1, 2)], rows)
        self.assertEqual((out["wins"], out["losses"]), (1, 1))
        self.assertEqual(out["first"], {"direct": {"insert": 1}, "assisted": {"preserve": 1}})

    def test_abstention_is_failure(self):
        row = predict(0, 0, ("no", "65536", "0"))
        self.assertEqual(row, (0, 0, None, None, 0))
        out = score([(0, 0)], [row])
        self.assertEqual((out["n"], out["direct_invalid"], out["assisted_invalid"]), (1, 1, 1))
        self.assertEqual(out["insert"], 1)

    def test_protocol(self):
        row = predict(1, 2, ("2", "0", "2"))
        for cases, rows in [([], []), ([(1, 2)], []), ([(1, 2)], [row, row]),
                            ([(1, 2)]*2, [row]*2), ([(2, 1)], [row]),
                            ([(1, 2)], [(1, 2, True, 0, 2)])]:
            with self.assertRaises(ValueError):
                score(cases, rows)

    def test_same_context(self):
        ctx = prompts(4294901761, 65535)
        self.assertEqual(len(set(ctx)), 3)
        for q in ctx:
            self.assertIn("w0=4294901761, w1=65535.", q)
            self.assertNotIn("4294967295", q)

    def test_equal_totals_can_hide_all_changes(self):
        cases = sum(panel([]), ())
        rows = []
        for i, (x, y) in enumerate(cases):
            value = int.from_bytes(x.to_bytes(4, "big")[:2] + y.to_bytes(4, "big")[2:], "big")
            direct = value ^ (i % 2)
            high = (value // 65536) ^ ((i + 1) % 2)
            rows.append(predict(x, y, (str(direct), str(high), str(value % 65536))))
        out = score(cases, rows)
        self.assertEqual((out["direct"], out["assisted"]), (12, 12))
        self.assertEqual((out["wins"], out["losses"]), (12, 12))
        self.assertEqual(out["first"], {"direct": {"insert": 12}, "assisted": {"preserve": 12}})

    def test_unchanged_is_sometimes_correct(self):
        from paired_move import unchanged_errors
        cases = [(0xABCD1234, 0xDEAD1234), (0xABCD1234, 0xDEAD4321), (0, 1)]
        rows = [predict(x, y, (str(x), "", "")) for x, y in cases[:2]]
        rows.append(predict(0, 1, ("invalid", "", "")))
        self.assertEqual(unchanged_errors(cases, rows),
                         dict(changed_required=2, unchanged_wrong=1, unchanged_correct=1))
