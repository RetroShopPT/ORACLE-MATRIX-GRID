import random
import unittest
from freeze_selection import choose_holdout


def question(op,x,y):
    return {"prompt": f"{op}:{x}:{y}", "answer": str(x+y), "key": (op,x,y)}
def key(r):
    return r.get("key")
def cases(seed):
    q=random.Random(seed)
    return [(op,q.getrandbits(32),q.getrandbits(32)) for op in range(10) for _ in range(2)]


class FreezeTests(unittest.TestCase):
    def setUp(self):
        self.old_cases=cases(1)
        self.old=[question(*c) for c in self.old_cases]
        self.first=question(*cases(2)[0])
    def choose(self, lineage=None, practice=None, earlier=None, exact=(), extra=()):
        return choose_holdout(question,key,lineage or [],practice or [],earlier or [],
                              exact,self.old,self.old_cases,2,extra)
    def test_baseline_and_exclude_prior_lineage(self):
        b=self.choose()
        self.assertEqual(b["novel"][0],self.first)
        o=self.choose(lineage=[self.first])
        self.assertNotIn(self.first,o["novel"])
        self.assertEqual(len(o["novel"]),20)
    def test_previous_eval_projection_exclusion(self):
        other=dict(self.first,prompt="equivalent representation")
        self.assertNotIn(self.first,self.choose(earlier=[other])["novel"])
    def test_exact_and_extra_keys(self):
        self.assertNotIn(self.first,self.choose(exact=[self.first["prompt"]])["novel"])
        self.assertNotIn(self.first,self.choose(extra=[self.first["key"]])["novel"])
    def test_regression_filtered_not_resampled(self):
        o=self.choose(practice=[self.old[0]])
        self.assertEqual(o["regression"],self.old[1:])
        self.assertEqual(o["old_regression_excluded"],1)
    def test_unknown_counts(self):
        o=self.choose(earlier=[{"prompt":"unrecognized"}])
        self.assertEqual(o["earlier_rows"],1)
        self.assertEqual(o["earlier_recognized"],0)
    def test_unknown_lineage_rejects(self):
        with self.assertRaisesRegex(ValueError,"unrecognized lineage"):
            self.choose(lineage=[{"prompt":"unrecognized"}])
    def test_regression_floor(self):
        with self.assertRaisesRegex(ValueError,"insufficient"):
            self.choose(lineage=self.old[:11])
    def test_reproducibility(self):
        self.assertEqual(self.choose(),self.choose())
    def test_prior_pool_shape(self):
        self.old_cases=self.old_cases[:-1]
        with self.assertRaisesRegex(ValueError,"size"):
            self.choose()
if __name__=="__main__": unittest.main()
