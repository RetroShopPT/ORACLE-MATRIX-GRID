import unittest
from frozen_transfer import choose_groups, contrasts, validate, paired_scores

class Tests(unittest.TestCase):
    def setUp(self):
        self.u = tuple("abcdefghij")
        self.block = {(t, tuple("abcd")) for t in "abcd"}
        self.rows = list(contrasts(choose_groups(self.u, self.block, 42)))

    def test_coverage(self):
        out = validate(self.rows, self.u, self.block)
        self.assertEqual(out["target_count"], 10)
        self.assertEqual(out["cases"], out["menu_only_ceiling"]*4)
        self.assertFalse(any((t,tuple(sorted(o))) in self.block for t,o,_ in self.rows))

    def test_same_menu_all_targets(self):
        for _, opts, _ in self.rows:
            self.assertEqual({a for t,o,a in self.rows if o==opts}, {1,2,3,4})

    def test_invalid(self):
        for rows in (self.rows[:-1], self.rows+[self.rows[0]],
                     [(self.rows[0][0],self.rows[0][1],False)]+self.rows[1:]):
            with self.assertRaises(ValueError):
                validate(rows,self.u,self.block)
        with self.assertRaises(ValueError):
            validate(list(contrasts([tuple("abcd")])),self.u,self.block)
        with self.assertRaises(ValueError):
            choose_groups("abcd",self.block,0)

    def test_pairs(self):
        rows=[dict(id=str(i),family="execute" if i==2 else "translate",answer="1") for i in range(4)]
        b=[dict(id=str(i),complete=True,text=x) for i,x in enumerate(["1","0","0","1"])]
        c=[dict(id=str(i),complete=i!=3,text=x) for i,x in enumerate(["0","1","1","1"])]
        v=paired_scores(rows,b,c)
        self.assertEqual(v["translate"],dict(total=3,baseline=2,candidate=1,gains=1,regressions=2,baseline_incomplete=0,candidate_incomplete=1))
        self.assertEqual(v["execute"]["gains"],1)
        for out in (c[:-1],c[::-1], [dict(c[0],complete=1)]+c[1:]):
            with self.assertRaises(ValueError):paired_scores(rows,b,out)
        with self.assertRaises(ValueError):paired_scores(rows[:1]+rows[:1],b[:1]+b[:1],c[:1]+c[:1])

if __name__=="__main__":
    unittest.main()
