"""Public synthetic parity checks against a separately supplied pinned PR78 baseline."""
import argparse
from pathlib import Path
import random
import unittest
from bench_extended_latency import load, BASELINE_SHA256, rows

BASE, CAND = None, None


class RouteParity(unittest.TestCase):
    def compare_route(self, q):
        events = []
        sentinel = object()
        def fb(q):
            events.append(q)
            return sentinel
        expected = BASE.experimental_route(q, fb)
        old_events = events[:]
        events.clear()
        actual = CAND.experimental_route(q, fb)
        self.assertEqual(actual, expected)
        self.assertEqual(events, old_events)

    def test_fixed_corpora_and_spellings(self):
        for q in rows()["mixed"]:
            self.compare_route(q)
            self.compare_route(q.lower())
            self.compare_route("  \t" + q.replace(" ", "\t  ") + "? \n ")

    def test_mutated_and_bounded_requests(self):
        rng = random.Random(20261228180)
        corpus = rows()["supported"]
        alphabet = " <>\t\n+-/xZ0123456789?ABC" + "\u00e9\u200b"
        for _ in range(4096):
            q = rng.choice(corpus)
            i = rng.randrange(len(q)+1)
            q = q[:i]+rng.choice(alphabet)+q[i+rng.randrange(2):]
            self.compare_route(q)
        for q in [None, 42, False, [], {}, b"M68K", "x"*161, "", " " * 160,
                  "68000 ADDX.W SRC=0000000001 DST=0000000000 X=1 Z=1",
                  "NEO68K SUBX.L SRC=4294967295 DST=4294967295 X=1 Z=0",
                  "M68K SUBX.L SRC=4294967296 DST=0 X=1 Z=1",
                  "M68K ADDX.B SRC=0X100 DST=0 X=0 Z=1"]:
            self.compare_route(q)

    def test_public_arithmetic_rejection_types(self):
        class IntChild(int):
            pass
        def outcome(fn,args):
            try:
                return ("answer",fn(*args))
            except Exception as e:
                return ("error",type(e),str(e))
        values=[-1,0,1,2,255,256,2**32,True,False,IntChild(1),None,0.0,"1"]
        base=["ADDX",8,1,2,0,1]
        for n in (1,2,3,4,5):
            for value in values:
                args=list(base)
                args[n]=value
                self.assertEqual(outcome(BASE.extended_ccr,args), outcome(CAND.extended_ccr,args))
        for op in ("ADDX","SUBX","ADD",None,8):
            args=[op,*base[1:]]
            self.assertEqual(outcome(BASE.extended_ccr,args), outcome(CAND.extended_ccr,args))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--baseline",type=Path,required=True)
    parser.add_argument("--candidate",type=Path,required=True)
    args=parser.parse_args()
    BASE=load(args.baseline,"parity_base",BASELINE_SHA256)
    CAND=load(args.candidate,"parity_candidate")
    unittest.main(argv=[__file__],verbosity=2)
