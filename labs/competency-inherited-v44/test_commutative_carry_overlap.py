import unittest
from commutative_carry_overlap import canonical, compare, carry_capacity, FAMILY


def key(a,b):
    return FAMILY+(a,b)


def ripple_carry(a,b):
    c=0
    for bit in range(8):
        x=(a>>bit)&1
        y=(b>>bit)&1
        c=(x&y)|((x^y)&c)
    return c


class CarryTests(unittest.TestCase):
    def test_all_pairs_against_independent_ripple_reference(self):
        seen={}
        for a in range(256):
            for b in range(256):
                k=canonical(key(a,b))
                self.assertEqual(k,canonical(key(b,a)))
                self.assertEqual(ripple_carry(a,b),int(a+b>=256))
                c=ripple_carry(a,b)
                if k in seen:
                    self.assertEqual(c,seen[k])
                seen[k]=c
        self.assertEqual(len(seen),32896)

    def test_counterexample_and_same_denominator(self):
        m=compare([key(1,255),key(3,3),None],
                  [key(255,1),key(3,3),key(1,255),None,key(0,0)])
        self.assertEqual((m["ordered_hits"],m["commutative_hits"],m["target_rows"]),
                         (2,3,5))
        self.assertEqual(m["additional_by_family"],{"add.b-c":1})
        self.assertEqual((m["source_unknown"],m["target_unknown"]),(1,1))

    def test_no_answer_only_equivalence(self):
        self.assertEqual(compare([key(1,255)],[key(2,254)])["commutative_hits"],0)

    def test_no_sub_or_full_register_equivalence(self):
        for op in ("sub.b-c","move.b-full","add.b-full","add.l"):
            a=("m68k",op,1,255)
            b=("m68k",op,255,1)
            self.assertEqual(canonical(a),a)
            self.assertEqual(compare([a],[b])["commutative_hits"],0)

    def test_invalid_key(self):
        for k in (FAMILY, FAMILY+(True,1),FAMILY+(256,1),FAMILY+(-1,4)):
            with self.assertRaises(ValueError):
                canonical(k)

    def test_capacity(self):
        self.assertEqual(carry_capacity([key(1,2),key(2,1),key(2,2),None]),
                         {"universe":32896,"covered":2,"remaining":32894})


if __name__=="__main__":
    unittest.main()
