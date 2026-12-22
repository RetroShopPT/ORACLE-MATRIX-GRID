import unittest
from block import solve,compose,parse,assess,prompt,first_prompt
class Block(unittest.TestCase):
    def test_wrap(self):
        self.assertEqual(solve(0xffffffff,1),(0,1))
        self.assertEqual(solve(0x80000000,0x80000000),(0,0x80000000))
    def test_order(self):
        self.assertEqual(solve(1,1),(2,3))
        self.assertNotEqual(solve(1,1)[1],(1^1)+1)
    def test_edges(self):
        self.assertEqual(solve(0,0),(0,0))
        self.assertEqual(solve(0xffffffff,0xffffffff),(0xfffffffe,1))
    def test_width(self):
        for v in (-1,1<<32,True,None):
            with self.assertRaises(ValueError):solve(v,0)
            with self.assertRaises(ValueError):compose(0,v)
    def test_parse(self):
        for s in ("-1","4294967296","0xFF","1 2","01","answer 3",None):
            self.assertIsNone(parse(s))
        self.assertEqual(parse("4294967295"),4294967295)
        self.assertEqual(parse("0"),0)
    def test_substep_error(self):
        r=assess([(1,1),(0xffffffff,1)],["3","2"],["1","0"])
        self.assertEqual((r["direct"],r["substep"],r["assisted"],r["gains"],r["regressions"]),(1,1,1,1,1))
    def test_no_format_as_gain(self):
        r=assess([(1,1)],["3"],["answer 2"])
        self.assertEqual((r["direct"],r["assisted"],r["substep_format_error"]),(1,0,1))
    def test_length(self):
        with self.assertRaises(ValueError):assess([(1,1)],[],["2"])
    def test_prompt(self):
        self.assertIn("add w0,w0,w1; eor w0,w0,w1",prompt(1,1))
        self.assertNotIn("eor",first_prompt(1,1))
if __name__=="__main__":unittest.main()
