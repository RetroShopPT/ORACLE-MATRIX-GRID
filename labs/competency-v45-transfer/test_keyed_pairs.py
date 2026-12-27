"""Synthetic controls of the correlation contract, not model holdout."""
import json
import unittest

from bench_keyed_pairs import ROWS, CONFIG, legacy, replies, correct
from keyed_pairs import run_keyed_token_pairs


def run(gen, rows=ROWS, check=lambda:None, **kwargs):
    config=dict(CONFIG)
    config.update(kwargs)
    return run_keyed_token_pairs(rows,gen,check,**config)


class KeyedTests(unittest.TestCase):
    def test_order_and_permutations_preserve_entire_report(self):
        expected=legacy("ordered",0)
        for mode in ("ordered","reverse_candidate","shuffle"):
            for seed in range(8):
                r=run(lambda arm,req:replies(arm,req,mode,seed))
                self.assertEqual(r,expected)
                self.assertTrue(correct(r))

    def test_duplicate_and_foreign(self):
        for mode in ("duplicate_candidate","foreign_candidate"):
            with self.assertRaisesRegex(ValueError,"identity"):
                run(lambda arm,req:replies(arm,req,mode,0))

    def test_lengths_and_shapes(self):
        for modify in (lambda x:x[:-1], lambda x:x+x[:1], lambda x:iter(x),
                       lambda x:[(x[0][0],)]+x[1:], lambda x:[None]+x[1:],
                       lambda x:[([x[0][0]],x[0][1])]+x[1:],
                       lambda x:[(True,x[0][1])]+x[1:]):
            def gen(arm,req):
                out,timing=replies(arm,req,"ordered",0)
                return modify(out),timing
            with self.assertRaisesRegex(ValueError,"keyed"):
                run(gen)

    def test_stale_from_previous_arm_and_batch(self):
        saved=[]
        for stale_at in (1,2,3):
            saved.clear()
            def gen(arm,req):
                out,timing=replies(arm,req,"ordered",0)
                saved.append(out)
                return (saved[0] if len(saved)==stale_at+1 else out),timing
            with self.assertRaisesRegex(ValueError,"identity"):
                run(gen)

    def test_stale_from_previous_run(self):
        saved=[]
        def record(arm,req):
            out,t=replies(arm,req,"ordered",0)
            saved.append(out)
            return out,t
        run(record)
        with self.assertRaisesRegex(ValueError,"identity"):
            run(lambda a,r:(saved[0],dict(total_ms=7,first_step_ms=2)))

    def test_identical_prompts_tail_and_sanitized_output(self):
        rows=[dict(id=str(i),prompt="100",answer="100",family="execute") for i in range(11)]
        seen=[]
        def gen(arm,req):
            seen.extend(t for t,_ in req)
            self.assertTrue(all(p=="100" for _,p in req))
            out,t=replies(arm,req,"reverse_candidate",0)
            return [list(item) for item in out],t
        result=run(gen,rows,batch_size=4)
        self.assertEqual(len(seen),22)
        self.assertEqual(len(set(seen)),22)
        self.assertTrue(correct(result))
        self.assertEqual(result["timing"]["baseline"]["batches"],3)
        encoded=json.dumps(result)
        self.assertTrue(all(ticket not in encoded for ticket in seen))

    def test_diagnostics_off_and_token_contract(self):
        baseline=run(lambda a,r:replies(a,r,"ordered",0),diagnostics=False)
        self.assertNotIn("completion_reasons",baseline)
        self.assertEqual(baseline,run(lambda a,r:replies(a,r,"shuffle",1),diagnostics=False))
        def malformed(arm,req):
            o,t=replies(arm,req,"ordered",0)
            o[-1]=(o[-1][0],(100,9,100))
            return o,t
        with self.assertRaisesRegex(ValueError,"non-padding"):
            run(malformed)

    def test_malformed_identity_precedes_decoding(self):
        calls=[]
        with self.assertRaisesRegex(ValueError,"identity"):
            def gen(a,r):
                out,t=replies(a,r,"ordered",0)
                return out[:-1]+[("unknown",out[-1][1])],t
            run(gen,decode=lambda x:calls.append(x) or "100")
        self.assertEqual(calls,[])

    def test_no_retry_after_gate_change_or_bad_timing(self):
        calls=[]
        def gen(a,r):
            calls.append(a)
            return replies(a,r,"ordered",0)
        def check():
            if calls: raise RuntimeError("deferred")
        with self.assertRaisesRegex(RuntimeError,"deferred"):
            run(gen,check=check)
        self.assertEqual(calls,["baseline"])
        def invalid(a,r):
            out,t=replies(a,r,"ordered",0)
            return out,dict(t,total_ms=0)
        with self.assertRaisesRegex(ValueError,"timing"):
            run(invalid)

    def test_producer_mislabel_not_proven_detectable(self):
        def gen(a,r):
            out,t=replies(a,r,"ordered",0)
            if a=="candidate":
                # Tickets are valid but producer has attached wrong payloads.
                out=[(ticket,other[1]) for (ticket,_),other in zip(out,reversed(out))]
            return out,t
        result=run(gen)
        self.assertFalse(correct(result))
        self.assertEqual(sum(f["candidate"] for f in result["scores"].values()),0)


if __name__=="__main__":
    unittest.main()
