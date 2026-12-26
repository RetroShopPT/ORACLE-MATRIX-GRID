import unittest
from completion_diagnostics import inspect_completion, Counts, CODES, ARMS
from token_contract import decode_evidence
from frozen_transfer import paired_scores

EOS=(90,91)
PAD=0
SPECIALS=(0,80,81,90,91)
BUDGET=4

# Artificial token ids, not actual held-out prompts, weights or responses.
FIXTURES=(
    ((7,90),"terminal_clean"),
    ((7,91,0,0),"terminal_clean"),
    ((90,0),"terminal_empty"),
    ((80,7,90),"terminal_control_payload"),
    ((7,0,91,0),"terminal_control_payload"),
    ((7,8,2,3),"budget_clean"),
    ((7,80,2,3),"budget_control_payload"),
    ((7,8),"short_clean"),
    ((7,80),"short_control_payload"),
    ((0,),"short_control_payload"),
)

def decode(ids):
    return "".join(str(i) for i in ids if i not in SPECIALS)

def legacy(seq):
    return decode_evidence(seq,EOS,PAD,BUDGET,SPECIALS,decode)

def observe(seq):
    return inspect_completion(seq,EOS,PAD,BUDGET,SPECIALS,decode)


class CompletionDiagnosticTests(unittest.TestCase):
    def test_exact_reason_and_unchanged_evidence(self):
        for seq,expected in FIXTURES:
            with self.subTest(seq=seq):
                ev,n,code=observe(seq)
                self.assertEqual((ev,n),legacy(seq))
                self.assertEqual(code,expected)
        self.assertEqual(set(code for _,code in FIXTURES),set(CODES))

    def test_fatal_structure_is_not_a_count(self):
        for seq in ((),(7,90,80),(7,True),(7,)*5,(-1,90)):
            with self.subTest(seq=seq):
                for fn in (legacy,observe):
                    with self.assertRaises(ValueError):fn(seq)

    def test_eos_equal_pad_and_generator_contract(self):
        result=inspect_completion([7,90,90],iter([90]),90,4,iter([90]),decode)
        self.assertEqual(result,({"text":"7","complete":True},2,"terminal_clean"))

    def test_control_without_special_listing(self):
        result=inspect_completion([7,2,90],[90],2,4,[],decode)
        self.assertEqual(result,({"text":"","complete":False},3,"terminal_control_payload"))

    def test_empty_terminal_does_not_count_as_correct(self):
        ev,n,code=observe((90,))
        row=[{"id":"a","family":"execute","answer":"7"}]
        r=paired_scores(row,[{"id":"a",**ev}],[{"id":"a",**ev}])
        self.assertEqual((code,r["execute"]["baseline"],r["execute"]["baseline_incomplete"]),
                         ("terminal_empty",0,0))

    def test_counts_same_score_and_no_raw(self):
        rows=[];old={a:[] for a in ARMS};new={a:[] for a in ARMS}
        counts=Counts({"translate":5,"execute":5})
        for i,(seq,_) in enumerate(FIXTURES):
            family="translate" if i<5 else "execute"
            rows.append({"id":str(i),"family":family,"answer":"7"})
            for arm in ARMS:
                ev,_=legacy(seq)
                ev2,_,code=observe(seq)
                old[arm].append({"id":str(i),**ev});new[arm].append({"id":str(i),**ev2})
                counts.add(arm,family,code)
        score=paired_scores(rows,old["baseline"],old["candidate"])
        self.assertEqual(score,paired_scores(rows,new["baseline"],new["candidate"]))
        out=counts.finish(score)
        for arm in ARMS:
            self.assertEqual(sum(sum(x.values()) for x in out[arm].values()),10)
            for x in out[arm].values():
                self.assertEqual(set(x),set(CODES))
                self.assertTrue(all(type(v) is int for v in x.values()))
        out["baseline"]["translate"]["terminal_clean"]=999
        self.assertNotEqual(out,counts.finish(score))

    def test_partial_or_mismatched_counters_rejected(self):
        count=Counts({"translate":1,"execute":0})
        score={"translate":{"total":1,"baseline_incomplete":1,"candidate_incomplete":1}}
        with self.assertRaises(ValueError):count.finish(score)
        count.add("baseline","translate","short_clean")
        count.add("candidate","translate","terminal_clean")
        with self.assertRaises(ValueError):count.finish(score)
        with self.assertRaises(ValueError):count.add("candidate","translate","short_clean")

    def test_untrusted_labels_and_expected_rejected(self):
        for bad in ({"translate":True,"execute":0},{"translate":1},{"translate":0,"execute":0},{"translate":-1,"execute":1}):
            with self.assertRaises(ValueError):Counts(bad)
        c=Counts({"translate":1,"execute":0})
        for args in (("x","translate","short_clean"),("baseline","x","short_clean"),("baseline","translate","raw payload")):
            with self.assertRaises(ValueError):c.add(*args)


if __name__=="__main__":
    unittest.main()
