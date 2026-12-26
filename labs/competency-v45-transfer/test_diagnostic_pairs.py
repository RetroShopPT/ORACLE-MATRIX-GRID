"""Original artificial controls; neither model training nor V45 holdout."""
import json
import unittest
from diagnostic_pairs import run_token_pairs
from completion_diagnostics import CODES
from paired_run import run_pairs
from token_contract import decode_evidence

# New synthetic vocabulary; no model-specific token IDs.
EOS = (29, 30)
PAD = 99
SPECIALS = (29, 30, 42, 99)
BUDGET = 5
# Each family sees one of each enum, with distinct sequences per arm.
CASES = (
    ((11, 29, 99), "terminal_clean", "11"),
    ((30, 99), "terminal_empty", "12"),
    ((42, 13, 29), "terminal_control_payload", "13"),
    ((14, 1, 2, 3, 4), "budget_clean", "14"),
    ((15, 42, 2, 3, 4), "budget_control_payload", "15"),
    ((16, 2), "short_clean", "16"),
    ((17, 99), "short_control_payload", "17"),
)

def decode(ids):
    return "".join(str(i) for i in ids if i not in SPECIALS)

def controls():
    return [dict(id=f"control-{i}", prompt=f"synthetic-token-control-{i}",
                 family="translate" if i % 2 == 0 else "execute",
                 answer=CASES[(i // 2)][2]) for i in range(14)]

def generator(arm, prompts):
    vals = []
    for p in prompts:
        case = int(p.rsplit("-", 1)[1]) // 2
        if arm == "candidate":
            # Reverse cases without altering the per-family histogram.
            case = 6 - case
        vals.append(CASES[case][0])
    # Deliberately fake claimed count: adapter must derive tokens itself.
    return vals, dict(total_ms=7, first_step_ms=2, tokens=999999)

def run(rows, gen=generator, check=lambda:None, diagnostics=False, **kwargs):
    config=dict(eos_ids=EOS,pad_id=PAD,budget=BUDGET,special_ids=SPECIALS,
                decode=decode,batch_size=4)
    config.update(kwargs)
    return run_token_pairs(rows,gen,check,diagnostics=diagnostics,**config)

def original(rows, gen=generator, batch_size=4):
    def generate(arm, prompts):
        seqs, timing=gen(arm,prompts)
        pairs=[decode_evidence(s,EOS,PAD,BUDGET,SPECIALS,decode) for s in seqs]
        return [ev for ev,_ in pairs],dict(total_ms=timing["total_ms"],
                 first_step_ms=timing["first_step_ms"],tokens=sum(n for _,n in pairs))
    return run_pairs(rows,generate,lambda:None,batch_size)

class DiagnosticPairTests(unittest.TestCase):
    def test_reference_full_summary_and_exact_histograms(self):
        rows=controls()
        t=run(rows,diagnostics=True)
        reasons=t.pop("completion_reasons")
        self.assertEqual(t,original(rows))
        self.assertEqual(t,run(rows))
        self.assertEqual(t["rows"],14)
        self.assertEqual(t["scores"]["translate"]["baseline"],1)
        self.assertEqual(t["scores"]["execute"]["candidate"],0)
        for arm in reasons.values():
            for family in arm.values():
                self.assertEqual(family,{c:1 for c in CODES})
        self.assertEqual(t["timing"]["baseline"]["output_tokens"],40)
        self.assertEqual(t["timing"]["candidate"]["output_tokens"],40)

    def test_equal_failed_scores_reasons_distinct(self):
        rows=[dict(id=str(i),prompt=f"new-control-{i}",family="execute",answer="18")
              for i in range(5)]
        def gen(arm,p):
            seq=(42,18,29) if arm=="baseline" else (18,1,2)
            return [seq]*len(p),dict(total_ms=2,first_step_ms=1)
        old=run(rows,gen)
        self.assertEqual(old["scores"]["execute"]["baseline"],0)
        self.assertEqual(old["scores"]["execute"]["candidate"],0)
        self.assertEqual(old["scores"]["execute"]["baseline_incomplete"],5)
        self.assertEqual(old["scores"]["execute"]["candidate_incomplete"],5)
        new=run(rows,gen,diagnostics=True)
        rs=new.pop("completion_reasons")
        self.assertEqual(old,new)
        self.assertEqual(rs["baseline"]["execute"]["terminal_control_payload"],5)
        self.assertEqual(rs["candidate"]["execute"]["short_clean"],5)

    def test_alternation_partial_tail_and_only_prompts_in_generator(self):
        rows=controls()
        calls=[]
        def gen(arm,p):
            calls.append((arm,p))
            self.assertTrue(all(type(x) is str and x.startswith("synthetic-token-control-") for x in p))
            return generator(arm,p)
        r=run(rows,gen,diagnostics=True)
        self.assertEqual([x[0] for x in calls],["baseline","candidate","candidate","baseline",
                                                  "baseline","candidate","candidate","baseline"])
        self.assertEqual([len(x[1]) for x in calls],[4,4,4,4,4,4,2,2])
        for a,b in zip(calls[::2],calls[1::2]):
            self.assertEqual(a[1],b[1])
        self.assertEqual(r["timing"]["baseline"]["batches"],4)

    def test_single_family_and_duplicate_prompts(self):
        rows=[dict(id=str(i),prompt="synthetic-token-control-0",family="translate",answer="11") for i in range(3)]
        r=run(rows,diagnostics=True,batch_size=9)
        self.assertEqual(sum(r["completion_reasons"]["baseline"]["execute"].values()),0)
        self.assertEqual(r["scores"]["translate"]["baseline"],3)

    def test_fatal_late_batch_never_returns_partial_summary(self):
        for bad in ((),(11,29,42),(11,True),(11,)*6):
            def gen(arm,p):
                seq,t=generator(arm,p)
                if p[-1].endswith("-13"):seq[-1]=bad
                return seq,t
            for flag in (True,False):
                with self.assertRaises(ValueError):
                    run(controls(),gen,diagnostics=flag)

    def test_missing_or_extra_output_rejected(self):
        for shift in (-1,1):
            def gen(arm,p):
                seq,t=generator(arm,p)
                return (seq[:-1] if shift<0 else seq+seq[:1]),t
            for flag in (True,False):
                with self.assertRaises(ValueError):
                    run(controls(),gen,diagnostics=flag)

    def test_incomplete_execution_if_resource_gate_changes(self):
        calls=[]
        def gen(arm,p):
            calls.append(arm)
            return generator(arm,p)
        def check():
            if len(calls)>1:raise RuntimeError("deferred")
        with self.assertRaises(RuntimeError):
            run(controls(),gen,check,diagnostics=True)
        self.assertEqual(len(calls),2)

    def test_invalid_timing_cannot_be_rescued(self):
        def gen(arm,p):
            seq,t=generator(arm,p);t["total_ms"]=1
            return seq,t
        with self.assertRaises(ValueError):run(controls(),gen,diagnostics=True)

    def test_invalid_rows_and_config_fail_before_generator(self):
        def never(*x):self.fail("generator should not be called")
        rows=controls()
        for bad in ([],rows+rows[:1],[dict(rows[0],family="raw")]):
            with self.assertRaises(ValueError):run(bad,never,diagnostics=True)
        with self.assertRaises(ValueError):run(rows,never,diagnostics=1)

    def test_return_contains_only_fixed_enums_no_raw(self):
        r=run(controls(),diagnostics=True)
        serialized=json.dumps(r,sort_keys=True)
        self.assertNotIn("synthetic-token-control",serialized)
        self.assertNotIn("control-0",serialized)
        for key in ("text","prompt","id","tokens"):
            self.assertNotIn('"'+key+'"',serialized)
        self.assertEqual(set(r["completion_reasons"]),{"baseline","candidate"})

    def test_eos_misconfiguration_does_not_rescue_answer(self):
        rows=[dict(id="new",prompt="new-synthetic",answer="11",family="execute")]
        def gen(a,p):return [(11,29)],dict(total_ms=2,first_step_ms=1)
        approved=run(rows,gen,diagnostics=True)
        mismatch=run(rows,gen,diagnostics=True,eos_ids=(30,))
        self.assertEqual(approved["scores"]["execute"]["baseline"],1)
        self.assertEqual(mismatch["scores"]["execute"]["baseline"],0)
        self.assertEqual(mismatch["completion_reasons"]["baseline"]["execute"]["short_control_payload"],1)

if __name__=="__main__":
    unittest.main()
