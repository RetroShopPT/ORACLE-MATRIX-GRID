import itertools
import re
import unittest

from swap_named import evaluate, make_rows

XS = [0x12340000, 0xDEAD0021, 0x0001FFFF, 0xFFFEABCD, 1, 0xFEDC1234, 0x70001234, 0x9999AAAA]


def mock(policy):
    def generate(v, prompts):
        out = []
        for p in prompts:
            pairs = re.findall(r"(HIGH|LOW)=([0-9A-F]{4})", p)
            target = re.search(r"value of (LOW|HIGH)\.", p)[1]
            val, complete = policy(v, pairs, target)
            out.append(dict(complete=complete, text=val))
        return out, dict(total_ms=1, first_step_ms=.1, tokens=20)
    return generate


def run(policy):
    return evaluate(XS, make_rows(XS), mock(policy), lambda: None)


class Named(unittest.TestCase):
    def test_positions_and_reference(self):
        xs = [(i<<16) | (65535-i) for i in range(256)]
        rows = make_rows(xs)
        for i,x in enumerate(xs):
            a,b,c,d = rows[i*4:i*4+4]
            for r, ref in zip((a,b,c,d), (x%65536, x%65536, x//65536, x//65536)):
                self.assertEqual(r["answer"], "%04X"%ref)
                self.assertEqual(r["prompt"].split(".")[0].split(", ")[r["position"]],
                                 r["mode"].split("_")[0].upper()+"="+r["answer"])
            self.assertEqual(a["position"], 1-b["position"])
            self.assertEqual(a["position"], 1-c["position"])
        for j in range(0,len(rows),16):
            for k in range(4):
                self.assertEqual(sum(r["position"] for r in rows[j+k:j+16:4]),2)

    def test_fixed_position(self):
        for p, side in enumerate(("left","right")):
            r = run(lambda v,pairs,t: (pairs[p][1],True))
            for c in r["scores"].values():
                for key in ("low","high"):
                    self.assertEqual(c[key+"_always_"+side],8)
                self.assertEqual(c["both_robust"],0)
                self.assertEqual(c["assisted_exact"],0)

    def test_gain_and_regression(self):
        def policy(v,pairs,t):
            low = int(dict(pairs)["LOW"],16)
            correct = (v == "baseline") == (low < 256)
            return (dict(pairs)[t] if correct else "bad",True)
        r = run(policy)
        for delta in r["changes"].values():
            self.assertEqual(delta,dict(gain=5,regression=3))

    def test_isolate_each_field(self):
        for key in ("LOW","HIGH"):
            r = run(lambda v,pairs,t:(dict(pairs)[key],True))
            for c in r["scores"].values():
                self.assertEqual(c[key.lower()+"_robust"],8)
                self.assertEqual(c["both_robust"],0)
                self.assertEqual(c["first_high" if key=="LOW" else "first_low"],16)

    def test_all_combinations(self):
        for codes in itertools.product(range(4), repeat=4):
            def policy(v,pairs,t):
                k = codes[2*int(t=="HIGH")+int(pairs[0][0]!=t)]
                word = dict(pairs)[t]
                return (word,dict(pairs)["LOW" if t=="HIGH" else "HIGH"],word+" ",word)[k], k!=3
            for c in run(policy)["scores"].values():
                self.assertEqual(c["both_robust"],8*int(not any(codes)))
                self.assertEqual(c["assisted_exact"],8*((codes[0]==codes[3]==0)+(codes[1]==codes[2]==0)))
                self.assertEqual(c["assisted_exact"]+c["first_low"]+c["first_high"],16)

    def test_guards(self):
        for xs in (XS[:3], XS[:3]+[0], XS[:3]+[0x00001234]):
            with self.assertRaises(ValueError):
                make_rows(xs)
        rows = make_rows(XS)
        with self.assertRaises(ValueError):
            evaluate(XS,rows[::-1],None,lambda:None)
        for t,n,size in ((float("nan"),4,4),(1,3,4),(1,4,3),(.01,4,4)):
            with self.assertRaises(ValueError):
                evaluate(XS,rows,lambda *_:([{}]*size,
                         dict(total_ms=t,first_step_ms=.1,tokens=n)),lambda:None)
        def pause():
            raise InterruptedError
        with self.assertRaises(InterruptedError):
            evaluate(XS,rows,None,pause)
