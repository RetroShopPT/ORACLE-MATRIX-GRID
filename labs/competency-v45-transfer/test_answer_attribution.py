import json
import unittest
from itertools import product
from bench_answer_attribution import run_fixture, ambiguous, oracle
from bench_terminal_control_pairs import B,C,CFG
from terminal_control_pairs import run_terminal_control_pairs

class Attribution(unittest.TestCase):
    def test_equal_legacy_reports_different_gain_causes(self):
        for answer in ("0","1"):
            a,b=ambiguous(answer)
            self.assertEqual(run_fixture(a,False),run_fixture(b,False))
            x,y=run_fixture(a,True),run_fixture(b,True)
            self.assertEqual(x["answer_attribution"]["execute"]["exact_prefix_correct"],1)
            self.assertEqual(y["answer_attribution"]["execute"]["exact_prefix_incorrect"],1)
            self.assertEqual(y["answer_attribution"]["execute"]["other_gain"],1)
            self.assertEqual(x["scores"],y["scores"])
    def test_exhaustive_fixture_partition(self):
        for f,i,j in product(("execute","translate"),range(len(B)),range(len(C))):
            cases=[(f,"1",B[i],C[j])]
            r=run_fixture(cases,True)
            self.assertEqual(r["answer_attribution"][f][oracle(i,j)],1)
            self.assertEqual(sum(r["answer_attribution"][f].values()),1)
            self.assertEqual(run_fixture(cases,False),{k:v for k,v in r.items() if k!="answer_attribution"})
    def test_aggregate_and_family_isolation(self):
        cases=[(f,"1",B[i],C[j]) for f,i,j in product(("execute","translate"),range(len(B)),range(len(C)))]
        r=run_fixture(cases,True)
        self.assertEqual(r["answer_attribution"]["execute"],r["answer_attribution"]["translate"])
        self.assertEqual(sum(r["answer_attribution"]["execute"].values()),42)
        self.assertEqual(run_fixture(cases,False),{k:v for k,v in r.items() if k!="answer_attribution"})
    def test_unsafe_config_refused_pre_generation(self):
        row=dict(id="id",family="execute",prompt="secret",answer="1")
        for paired,attr in ((False,True),(True,1),(True,None)):
            with self.assertRaises(ValueError):
                run_terminal_control_pairs([row],lambda *a:self.fail("generated"),lambda:None,paired=paired,answer_attribution=attr,**CFG)
    def test_empty_wrong_and_controlled_prefix(self):
        cases=[("execute","1",(8,9),(8,)),("execute","1",(1,7,8,9),(1,7,8))]
        r=run_fixture(cases,True)
        self.assertEqual(r["answer_attribution"]["execute"]["exact_prefix_incorrect"],1)
        self.assertEqual(r["answer_attribution"]["execute"]["other_neither_correct"],1)
    def test_no_prompt_or_raw_token_export(self):
        r=run_fixture([("execute","secret-123",(1,8,9),(1,8))],True)
        self.assertNotIn("secret",json.dumps(r))
        self.assertEqual(r["scores"]["execute"]["candidate"],0)
    def test_failed_pair_disallows_partial_attribution(self):
        row=dict(id="id",family="execute",prompt="p",answer="1")
        calls=[]
        def gen(a,req):
            calls.append(a)
            return ([(req[0][0],(1,8,9))] if a=="baseline" else []),dict(total_ms=7,first_step_ms=2)
        with self.assertRaises(ValueError):
            run_terminal_control_pairs([row],gen,lambda:None,paired=True,answer_attribution=True,**CFG)
        self.assertEqual(calls,["baseline","candidate"])

if __name__=="__main__":unittest.main()
