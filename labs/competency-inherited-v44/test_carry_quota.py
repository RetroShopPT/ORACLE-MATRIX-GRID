import unittest
from carry_quota import capacity, stratum, STRATA
from commutative_carry_overlap import FAMILY

def k(a,b): return FAMILY+(a,b)

def ripple(a,b):
    carry=0
    for i in range(8):
        x,y=(a>>i)&1,(b>>i)&1
        carry=(x&y)|((x^y)&carry)
    return carry

class QuotaTests(unittest.TestCase):
    def test_exhaustive_independent_carry(self):
        for a in range(256):
            for b in range(256):
                self.assertEqual(ripple(a,b),int(stratum(a,b) in STRATA[2:]))
    def test_universe(self):
        r=capacity([])
        # Independent counts: enumerate both orientations then collapse
        expected={s:set() for s in STRATA}
        for a in range(256):
            for b in range(256):
                s=STRATA[0 if a+b<255 else 1 if a+b==255 else 2 if a+b==256 else 3]
                expected[s].add(frozenset((a,b)))
        self.assertEqual(sum(v["universe"] for v in r["strata"].values()),32896)
        self.assertEqual([r["strata"][s]["universe"] for s in STRATA],[len(expected[s]) for s in STRATA])
    def test_reverse_collision_at_boundaries(self):
        r=capacity([k(200,55),k(200,56),k(200,54),k(200,57)])
        self.assertEqual(r["false_novelty"],4)
        self.assertTrue(all(v["false_novelty"]==1 for v in r["strata"].values()))
    def test_order_and_multiplicity(self):
        r=capacity([k(200,55),k(55,200),k(200,55),k(128,128)])
        self.assertEqual((r["carry_rows"],r["ordered_distinct"],r["canonical_distinct"],r["false_novelty"]),(4,3,2,0))
    def test_unknown_blocks(self):
        r=capacity([None, k(4,5),("m68k","sub.b-c",3,2)])
        self.assertTrue(r["hypothetical_capacity"])
        self.assertEqual(r["status"],"unknown_projection_blocks_qualification")
        self.assertFalse(r["evaluation_admitted"])
    def test_exhaust_one_boundary(self):
        r=capacity(k(b,a) for a in range(128) for b in (255-a,))
        self.assertEqual(r["strata"]["eq255"]["canonical_remaining"],0)
        self.assertFalse(r["hypothetical_capacity"])
        self.assertEqual(r["status"],"insufficient_capacity")
    def test_no_cross_family(self):
        r=capacity([("m68k","sub.b-c",200,55),("m68k","add.b-full",200,55)])
        self.assertEqual(r["carry_rows"],0)
        self.assertEqual(r["false_novelty"],0)
    def test_malformed_refused(self):
        for key in [k(True,5),k(-1,5),k(0,256),FAMILY+(1,),["m68k","add.b-c",1,2]]:
            with self.assertRaises(ValueError): capacity([key])
        for quota in [True,0,-1,1.0]:
            with self.assertRaises(ValueError): capacity([],quota)

if __name__=="__main__": unittest.main()
