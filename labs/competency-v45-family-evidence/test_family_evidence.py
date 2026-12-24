import itertools
import unittest
from collections import defaultdict

from family_evidence import aggregate_bounds, paired_families, FIELDS


def rows_for(n, m):
    return [{"id": str(i), "family": "execute" if i < m else "translate"}
            for i in range(n)]


def phase(flags):
    flags = list(flags)
    return {"semantic": flags, "exact": flags.copy()}


def baseline(before, after):
    # Independent reference, counts alone (no family assignment).
    a, b = before["semantic"], after["semantic"]
    return dict(total=len(a), baseline=sum(a), candidate=sum(b),
                exact_before=sum(before["exact"]), exact_after=sum(after["exact"]),
                regressions=sum(x and not y for x,y in zip(a,b)))


class EvidenceTests(unittest.TestCase):
    def test_exhaustive_sharp_bounds_and_paired_totals(self):
        # Exhaustively enumerate transitions for every size <= 6 and all splits.
        cases = 0
        for n in range(1,7):
            for m in range(n+1):
                observed = defaultdict(list)
                rows = rows_for(n,m)
                for transitions in itertools.product(range(4), repeat=n):
                    before = phase(x in (2,3) for x in transitions)
                    after = phase(x in (1,3) for x in transitions)
                    ref = baseline(before,after)
                    got = paired_families(rows,before,after)
                    self.assertEqual({k:got["totals"][k] for k in ref},ref)
                    self.assertEqual(got["totals"]["corrections"],
                                     ref["candidate"]-ref["baseline"]+ref["regressions"])
                    g = got["families"]["execute"]
                    # Direct independent per-case assignment check.
                    sub = transitions[:m]
                    truth = [sum(x in (2,3) for x in sub),sum(x in (1,3) for x in sub),
                             sub.count(1),sub.count(2),sub.count(1)-sub.count(2)]
                    self.assertEqual([g["baseline"],g["candidate"],g["corrections"],
                                      g["regressions"],g["candidate"]-g["baseline"]],truth)
                    observed[tuple(ref[k] for k in ("total","baseline","candidate","regressions"))].append(truth)
                    cases += 1
                for score,vals in observed.items():
                    result=aggregate_bounds({"execute":m,"translate":n-m},
                        dict(zip(("total","baseline","candidate","regressions"),score)))
                    g=result["families"]["execute"]
                    keys=("baseline_range","candidate_range","corrections_range","regressions_range","net_gain_range")
                    expected=[[min(v),max(v)] for v in zip(*vals)]
                    self.assertEqual([g[k] for k in keys],expected)
        self.assertEqual(cases,36408)

    def test_same_total_different_competence(self):
        rows=rows_for(10,3)
        b=phase([False]*3+[True]*4+[False]*3)
        a=phase([False]*3+[True]*6+[False])
        c=phase([True]*2+[False]+[True]*4+[False]*3)
        self.assertEqual(baseline(b,a),baseline(b,c))
        self.assertEqual(paired_families(rows,b,a)["families"]["execute"]["corrections"],0)
        self.assertEqual(paired_families(rows,b,c)["families"]["execute"]["corrections"],2)
        bounds=aggregate_bounds({"execute":3,"translate":7},baseline(b,a))
        self.assertEqual(bounds["families"]["execute"]["net_gain_range"],[0,2])

    def test_invalid_inputs(self):
        rows=rows_for(2,1); good=phase([True,False])
        for r,b,a in [
            (rows[:1],good,good), (rows,{"semantic":[1,0],"exact":[True,False]},good),
            ([rows[0],rows[0]],good,good), ([dict(rows[0],family="unknown"),rows[1]],good,good),
            (rows,{"semantic":[False,False],"exact":[True,False]},good),
            ([],phase([]),phase([])),
        ]:
            with self.assertRaises((ValueError,TypeError)):
                paired_families(r,b,a)
        for scores in [
            dict(total=2,baseline=2,candidate=0,regressions=0),
            dict(total=2,baseline=1,candidate=2,regressions=1),
            dict(total=2,baseline=True,candidate=1,regressions=0),
            dict(total=3,baseline=1,candidate=1,regressions=0),
        ]:
            with self.assertRaises(ValueError):
                aggregate_bounds({"execute":1,"translate":1},scores)

    def test_exact_and_semantic_counts_separate(self):
        rows=rows_for(3,2)
        b={"semantic":[True,False,True],"exact":[False,False,True]}
        a={"semantic":[True,True,False],"exact":[True,False,False]}
        result=paired_families(rows,b,a)
        self.assertEqual({k:result["totals"][k] for k in baseline(b,a)},baseline(b,a))
        self.assertEqual(result["families"]["execute"]["exact_after"],1)
        self.assertEqual(result["families"]["execute"]["corrections"],1)
        self.assertEqual(result["families"]["translate"]["regressions"],1)

    def test_privacy_no_row_data_and_no_gain_claim(self):
        rows=[{"id":"synthetic-private-marker","family":"execute","prompt":"marker","answer":"marker"}]
        report=paired_families(rows,phase([False]),phase([True]))
        self.assertNotIn("marker",str(report))
        self.assertFalse(report["independence_verified"])
        self.assertFalse(report["model_weight_gain_verified"])
        self.assertEqual(set(report["families"]["execute"]),set(FIELDS))

if __name__=="__main__":
    unittest.main()
