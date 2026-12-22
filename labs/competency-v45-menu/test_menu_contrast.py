import unittest
from menu_contrast import Case, fit_menu_only, menu_only_score, menu_only_ceiling, contrastive_design, validate_design

class MenuContrastTests(unittest.TestCase):
    def setUp(self):
        self.ops = tuple("ABCDEFGHIJ")
        self.old = [Case("A", tuple("ABCD"), 1), Case("A", tuple("DCBA"), 4)]
        self.blocked = {c.coarse for c in self.old}
        self.cases = contrastive_design(self.ops, self.blocked)
    def test_shortcut_ignores_target_and_order(self):
        m = fit_menu_only(self.old)
        self.assertEqual(menu_only_score(m,[Case("A",tuple("BCAD"),3)]),dict(correct=1,answered=1,total=1))
    def test_ambiguous_abstains(self):
        self.assertEqual(fit_menu_only(self.old+[Case("B",tuple("ABCD"),2)]),{})
        self.assertEqual(menu_only_score({},self.old)["answered"],0)
    def test_ceiling(self):
        self.assertEqual(menu_only_ceiling(self.old),(2,2))
        self.assertEqual(menu_only_ceiling(self.cases),(len(self.cases)//4,len(self.cases)))
    def test_all_positions_and_labels(self):
        self.assertTrue(all(c.options[c.answer-1]==c.target for c in self.cases))
        for t in self.ops:
            counts=[sum(c.target==t and c.answer==i for c in self.cases) for i in range(1,5)]
            self.assertGreaterEqual(counts[0],2)
            self.assertEqual(len(set(counts)),1)
    def test_no_blocked_pair(self):
        self.assertFalse(any(c.coarse in self.blocked for c in self.cases))
    def test_missing_variant(self):
        with self.assertRaises(ValueError): validate_design(self.cases[:-1],self.ops,self.blocked)
    def test_duplicate(self):
        with self.assertRaises(ValueError): validate_design(self.cases+[self.cases[0]],self.ops,self.blocked)
    def test_overlap(self):
        with self.assertRaises(ValueError): validate_design(self.cases,self.ops,{self.cases[0].coarse})
    def test_bad_labels(self):
        for args in [("A",tuple("ABCD"),2),("A",tuple("AABC"),1),("J",tuple("ABCD"),1),("A",tuple("ABCD"),True)]:
            with self.assertRaises(ValueError): Case(*args)
    def test_impossible(self):
        from itertools import combinations
        blocked={(m[0],m) for m in combinations(self.ops,4)}
        with self.assertRaises(ValueError): contrastive_design(self.ops,blocked)
    def test_reproducibility(self):
        self.assertEqual(self.cases,contrastive_design(reversed(self.ops),self.blocked))
if __name__=="__main__": unittest.main()
