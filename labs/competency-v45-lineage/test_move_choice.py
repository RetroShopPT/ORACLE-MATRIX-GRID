import unittest
from itertools import permutations
from move_choice import evaluate, execute, order, parse, requests, OPS
from move_word import panel


class Choice(unittest.TestCase):
    def setUp(self):
        self.cases = sum(panel([]), ())

    def test_orders(self):
        for rev in (False, True):
            rows = [order(i, rev) for i in range(24)]
            self.assertEqual(set(rows), set(permutations(range(4))))
            for start in range(0, 24, 4):
                self.assertEqual({r.index(0) for r in rows[start:start+4]}, set(range(4)))
        for i, (x, y) in enumerate(self.cases):
            for rev, q in zip((False, True), requests(i, x, y)):
                for j, k in enumerate(order(i, rev), 1):
                    self.assertIn(f"{j}) {OPS[k]}", q)

    def test_constant_position(self):
        for p in range(1, 5):
            out = evaluate(self.cases, [(x,y,x,p,p) for x,y in self.cases])
            self.assertEqual(out["selected"], [6, 6])
            self.assertEqual(out["stable_correct"], 0)
            self.assertEqual(out["same_position"], 24)

    def test_semantic(self):
        for op in range(4):
            rows = [(x,y,x,order(i,False).index(op)+1,order(i,True).index(op)+1)
                    for i,(x,y) in enumerate(self.cases)]
            out = evaluate(self.cases, rows)
            self.assertEqual(out["same_operation"], 24)
            self.assertEqual(out["stable_correct"], 24 if not op else 0)
            self.assertEqual(out["stable_wrong"], 24 if op else 0)

    def test_bytes(self):
        for i in range(65536):
            x = i.to_bytes(2, "big") + (i ^ 0xabcd).to_bytes(2, "big")
            y = (i ^ 0x5555).to_bytes(2, "big") + ((i*257+19)%65536).to_bytes(2, "big")
            expected = (x[:2]+y[2:], y[2:]+x[2:], x[:2]+y[:2], x[:3]+y[3:])
            for k, v in enumerate(expected):
                self.assertEqual(execute(int.from_bytes(x,"big"), int.from_bytes(y,"big"), k),
                                 int.from_bytes(v, "big"))

    def test_accidental_matches(self):
        cases = tuple((i,i) for i in range(24))
        rows = [(x,y,x,order(i,False).index(3)+1,order(i,True).index(3)+1)
                for i,(x,y) in enumerate(cases)]
        s = evaluate(cases, rows)
        self.assertEqual((s["ambiguous"], s["numeric"], s["losses"]), (24,[24,24],24))

    def test_invalid(self):
        for v in ("0","5","01","1.","1 2","３",None,True):
            self.assertIsNone(parse(v))
        self.assertEqual(parse(" 4\n"), 4)
        rows = [(x,y,None,None,None) for x,y in self.cases]
        self.assertEqual(evaluate(self.cases,rows)["invalid"], [24,24])
        for bad in (rows[:-1], rows[::-1], rows + rows[:1], [(*rows[0][:4],True)] + rows[1:]):
            with self.assertRaises(ValueError):
                evaluate(self.cases,bad)
        for k in (-1,4,False,"1"):
            with self.assertRaises(ValueError):
                execute(1,2,k)

    def test_equal_low_byte_is_insufficient(self):
        x = 0x1234AB00
        for op in (0, 3):
            self.assertEqual(execute(x, 0x5678ABCD, op), 0x1234ABCD)
        self.assertEqual([op for op in range(4)
                          if execute(x, 0x567812CD, op) == 0x123412CD], [0])
