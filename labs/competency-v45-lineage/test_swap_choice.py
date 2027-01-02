import re
import unittest
from swap_choice import evaluate, make_rows, outcome

XS = [0x12340000, 0xDEAD0021, 0x0001FFFF, 0xFFFEABCD, 1, 0xFEDC1234, 0x70001234, 0x9999AAAA]


def evidence(s):
    return dict(complete=True, text=s)


def mock(policy):
    def generate(v, prompts):
        out = []
        for p in prompts:
            if p.startswith("Copy"):
                out.append(evidence(p[-4:]))
            else:
                x = re.search(r"0x([A-F0-9]{8})", p)[1]
                l, r = re.search(r"\[([A-F0-9]{4}), ([A-F0-9]{4})\]", p).groups()
                out.append(evidence(policy(v,x,l,r)))
        return out, dict(total_ms=1, first_step_ms=.1, tokens=20)
    return generate


class Choices(unittest.TestCase):
    def test_strict_pair(self):
        for j, k in enumerate(("always_left","always_right","always_other","robust")):
            r = evaluate(XS, make_rows(XS), mock(lambda v,x,l,r:(l,r,x[:4],x[4:])[j]), lambda:None)
            for s in r["scores"].values():
                self.assertEqual(s[k], 8)
                self.assertEqual(s["copy_exact"],8)
                self.assertEqual(s["robust"], 8 if j==3 else 0)

    def test_changes(self):
        r = evaluate(XS, make_rows(XS), mock(lambda v,x,l,r: l if v=="baseline" else x[4:]), lambda:None)
        self.assertEqual(r["changes"], {"gain":8})

    def test_positions(self):
        xs = [(i<<16) | (0xFFFF-i) for i in range(256)]
        rows = make_rows(xs)
        for i,x in enumerate(xs):
            a,b,c = rows[i*3:i*3+3]
            self.assertEqual(a["answer"], "%04X"%(x%65536))
            self.assertEqual(a["other"], "%04X"%(x//65536))
            self.assertEqual(a["position"], 1-b["position"])
        copies = {int(r["answer"],16) for r in rows[2::3]}
        self.assertEqual(len(copies),256)
        self.assertFalse(copies & {w for x in xs for w in divmod(x,65536)})

    def test_contract(self):
        rows = make_rows(XS)
        self.assertEqual(outcome(rows[0],dict(text="0000",complete=False)),"missing")
        self.assertEqual(outcome(rows[0],evidence("0000 ")),"format")
        self.assertEqual(outcome(rows[0],evidence("ABEF")),"wrong")
        for bad in (XS[:3], XS[:3]+[0xAAAA5555,0x5555AAAA]+XS[5:], XS[:3]+[0]):
            with self.assertRaises(ValueError):
                make_rows(bad)
        with self.assertRaises(ValueError):
            evaluate(XS,rows[::-1],None,lambda:None)
        with self.assertRaises(ValueError):
            evaluate(XS,rows,lambda *_:([],dict(total_ms=1,first_step_ms=0,tokens=4)),lambda:None)

    def test_combinations(self):
        # 6 x 6 distinct pairs per operand. Left and right refer to target position.
        for left in range(6):
            for right in range(6):
                def policy(v,x,l,r):
                    lo, hi = x[4:], x[:4]
                    k = left if l == lo else right
                    return (lo, hi, "F00D", "", "00000", "0000 ")[k]
                r = evaluate(XS,make_rows(XS),mock(policy),lambda: None)
                for c in r["scores"].values():
                    self.assertEqual(c["robust"], 8*int(left == right == 0))
                    self.assertEqual(c["always_other"],8*int(left == right == 1))
                    self.assertEqual(c["always_left"],8*int((left,right)==(0,1)))
                    self.assertEqual(c["always_right"],8*int((left,right)==(1,0)))
                    self.assertEqual(c["outside_menu"],8*int(max(left,right)>1))

    def test_nonfinite_and_abort(self):
        for t in (float("nan"),float("inf"), -.1):
            with self.assertRaises(ValueError):
                evaluate(XS,make_rows(XS),lambda *_:([evidence("0000")]*4,
                         dict(total_ms=t,first_step_ms=0,tokens=4)),lambda:None)
        def pause():
            raise InterruptedError
        with self.assertRaises(InterruptedError):
            evaluate(XS,make_rows(XS),None,pause)
