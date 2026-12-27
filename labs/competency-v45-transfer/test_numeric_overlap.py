import unittest
from numeric_overlap import Screen, ScreenLimit, key, word_carry

class OverlapTests(unittest.TestCase):
    def screen(self,a=0x1234,b=0xabcd):
        return Screen([("a","ADD.W D0=4660 D1=43981; C?",a,b)])
    def test_exact_prompt_baseline(self):
        s=self.screen();s.add({"prompt":" ADD.W D0=4660  D1=43981; C? "})
        self.assertEqual(s.summary()["baseline_exact_rejected"],1)
        self.assertEqual(s.summary()["combined_rejected"],1)
    def test_renamed_swapped_high_halves(self):
        for row in ({"question":"$FFFFABCD + $98881234"},
                    {"operands":[0xFFFFABCD,0x98761234]},
                    {"prompt":"-21555 + 4660"},
                    {"prompt":"0b1010101111001101 0x1234"},
                    {"prompt":"ABCD 1234"},
                    {"prompt":"４６６０ ４３９８１"}):
            s=self.screen();s.add(row)
            self.assertEqual(s.rejected(),{"a"},row)
            self.assertEqual(s.summary()["baseline_exact_rejected"],0)
    def test_cross_row_not_a_pair(self):
        s=self.screen();s.add({"operands":[4660]});s.add({"operands":[43981]})
        self.assertEqual(s.rejected(),set())
    def test_alternatives_not_distinct_operands(self):
        s=self.screen(10,16);s.add({"prompt":"10"})
        self.assertEqual(s.rejected(),set())
    def test_equal_values_two_occurrences(self):
        s=self.screen(1,1);s.add({"operands":[1]});self.assertFalse(s.rejected())
        s.add({"operands":[1,1]});self.assertEqual(s.rejected(),{"a"})
    def test_fail_closed_budgets_and_types(self):
        for row in ({"x":"1 "*400},{"x":1.0},{"x":"a"*32769},{"x":1<<65}):
            s=self.screen()
            with self.assertRaises(ScreenLimit):s.add(row)
            self.assertEqual(s.rows,0)
    def test_unique_and_invalid_candidates(self):
        with self.assertRaises(ValueError):Screen([("a","A",1,2),("b","B",0x10002,1)])
        with self.assertRaises(ValueError):Screen([("a","A",1,2),("a","B",1,3)])
        with self.assertRaises(ValueError):key(True,2)
        with self.assertRaises(ValueError):word_carry(-1,1)
    def test_carry_high_invariant(self):
        for a,b,w in ((0xffff,1,1),(0x7fff,1,0),(0xffffffff,0x12340001,1),(0xffff0000,0xabab0000,0)):
            self.assertEqual(word_carry(a,b),w)
            self.assertEqual(word_carry(a,b),int((b%65536)>65535-(a%65536)))
    def test_no_clearance_or_raw_in_summary(self):
        s=self.screen();s.add({"question":"$ABCD $1234"})
        self.assertEqual(s.summary(),dict(rows=1,candidates=1,baseline_exact_rejected=0,numeric_rejected=1,combined_rejected=1,additional_rejected=1,clearance=False))

if __name__=="__main__":unittest.main()
