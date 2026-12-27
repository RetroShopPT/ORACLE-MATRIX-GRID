import json
import unittest
from itertools import product
from bench_terminal_control_pairs import fixture, truth, B, C, CFG
from terminal_control_pairs import run_terminal_control_pairs

class TerminalControlTests(unittest.TestCase):
    def test_indistinguishable_aggregate_histories(self):
        same=[(0,0),(1,1)];cross=[(0,1),(1,0)]
        self.assertEqual(fixture(same,False),fixture(cross,False))
        x,y=fixture(same,True),fixture(cross,True)
        self.assertEqual(x["chat_terminal_transitions"]["execute"]["exact_prefix_transition"],2)
        self.assertEqual(y["chat_terminal_transitions"]["execute"]["exact_prefix_transition"],0)

    def test_every_fixture_and_unchanged_scores(self):
        pairs=list(product(range(len(B)),range(len(C))))
        for p in ([pair] for pair in pairs):
            old=fixture(p,False);new=fixture(p,True)
            self.assertEqual(old,{k:v for k,v in new.items() if k!="chat_terminal_transitions"})
            for v in new["chat_terminal_transitions"].values():self.assertEqual(v,truth(p))
        new=fixture(pairs,True)
        for v in new["chat_terminal_transitions"].values():self.assertEqual(v,truth(pairs))
        self.assertEqual(new,fixture(pairs,True,shuffle=False))
        self.assertNotIn("synthetic-",json.dumps(new))

    def test_empty_and_controlled_prefix(self):
        for pair,label in (((2,2),"exact_prefix_transition"),((3,3),"prefix_diverged"),((6,0),"exact_prefix_transition")):
            r=fixture([pair],True)
            self.assertEqual(r["chat_terminal_transitions"]["execute"][label],1)
        self.assertEqual(fixture([(2,2)],True)["scores"]["execute"]["candidate"],0)

    def test_no_retry_on_invalid_identity_or_structure(self):
        rows=[dict(id=str(i),family="execute",prompt=str(i),answer="1") for i in range(2)]
        for kind in ("missing","duplicate","unknown","post_terminal","bad_timing"):
            calls=[]
            def gen(arm,req):
                calls.append(arm)
                data=[(t,[1,8,9]) for t,p in req]
                if kind=="missing":data=data[:-1]
                if kind=="duplicate":data[-1]=data[0]
                if kind=="unknown":data[-1]=("unknown",data[-1][1])
                if kind=="post_terminal":data[-1]=(data[-1][0],[1,9,1])
                return data,dict(total_ms=0 if kind=="bad_timing" else 7,first_step_ms=2)
            with self.assertRaises(ValueError):
                run_terminal_control_pairs(rows,gen,lambda:None,paired=True,**CFG)
            self.assertEqual(calls,["baseline"])

    def test_gate_and_duplicate_row_abort(self):
        rows=[dict(id="r",family="execute",prompt="r",answer="1")]
        calls=[]
        def gen(a,req):
            calls.append(a)
            return [(t,[1,8,9]) for t,p in req],dict(total_ms=7,first_step_ms=2)
        def gate():
            if calls:raise RuntimeError("pause")
        with self.assertRaisesRegex(RuntimeError,"pause"):
            run_terminal_control_pairs(rows,gen,gate,paired=True,**CFG)
        self.assertEqual(calls,["baseline"])
        calls.clear()
        with self.assertRaises(ValueError):
            run_terminal_control_pairs(rows*2,gen,lambda:None,paired=True,**CFG)
        self.assertFalse(calls)

    def test_config_and_bounds(self):
        rows=[dict(id="r",family="execute",prompt="r",answer="1")]
        for update in (dict(chat_eos=9),dict(chat_eos=6),dict(chat_eos=True),dict(pad_id=8),
                       dict(budget=513),dict(batch_size=17),dict(legacy_eos=(9,9))):
            with self.assertRaises(ValueError):
                run_terminal_control_pairs(rows,lambda *a: self.fail("generator called"),
                                           lambda:None,paired=True,**(CFG|update))
        with self.assertRaises(ValueError):
            run_terminal_control_pairs(rows*257,lambda *a: self.fail("generator called"),lambda:None,paired=True,**CFG)

    def test_producer_payload_identity_limit(self):
        # Producer can attach a wrong sequence to a valid ticket; no claim
        # of detecting this. Score and paired evidence remain different.
        true=fixture([(1,1)],True)
        self.assertEqual(true["chat_terminal_transitions"]["execute"]["exact_prefix_transition"],1)
        self.assertEqual(true["scores"]["execute"]["candidate"],0)

if __name__=="__main__":unittest.main()
