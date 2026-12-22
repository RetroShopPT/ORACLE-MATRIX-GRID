import unittest
from carry16 import *

class CarryTest(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(steps(65535,0,1),(65535,0,65536,1))
        self.assertEqual(steps(65534,0,1),(65534,0,65535,0))
        self.assertEqual(steps(65535,65535,1),(65535,65535,131071,1))
        self.assertEqual(steps(65535,0,0)[-1],0)
    def test_high_bits(self):
        self.assertEqual(steps(0xffffffff,0xffff0000,1),steps(65535,0,1))
    def test_key_commutes(self):
        self.assertEqual(operand_key(0x10010,0x20020,1),operand_key(32,16,1))
        self.assertNotEqual(operand_key(16,32,1),operand_key(16,32,0))
    def test_domain_exclusion(self):
        self.assertEqual(exclusion_key("ARM64: "+prompt(15,26,1)[6:]),operand_key(15,26,1))
        self.assertIsNone(lookup("ARM64: "+prompt(15,26,1)[6:]))
    def test_parse_valid(self):
        for x,y,cin in [(0,0,0),(2**32-1,2**32-1,1)]:
            self.assertEqual(parse(prompt(x,y,cin)),(x,y,cin))
            self.assertEqual(parse(prompt(x,y,cin)[6:]),(x,y,cin))
    def test_bad_arguments(self):
        for args in [(True,1,1),(1,True,0),(1,1,True),(-1,0,0),(2**32,0,1),(0,2**32,1),(1,1,2)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                steps(*args)
    def test_abstain(self):
        q=prompt(1,2,1)
        for bad in [q+" extra",q.replace("1 and","01 and"),q.replace("1 and","-1 and"),q.replace("1 and",str(2**32)+" and"),
                    q.replace("carry-in 1","carry-in 2"),q.replace("16","32"),q.replace("carry-out","CCR"),
                    q.replace("1 and","١ and"),q+"\n",None,{},q.replace("M68K: ","ARM64: ")]:
            with self.subTest(bad=bad):self.assertIsNone(lookup(bad))
    def test_exact_lookup(self):
        self.assertEqual(lookup(prompt(65535,0,1)),{"answer":"1","complete":True,"generation_performed":False})
    def test_fallback_preserved(self):
        calls=[]
        def original(q):calls.append(q);return {"a":q}
        route=wrap_lookup(original)
        self.assertEqual(route(prompt(1,2,0))["answer"],"0")
        self.assertEqual(route("unsupported"),{"a":"unsupported"})
        self.assertEqual(calls,["unsupported"])
    def test_score_trace_correct(self):
        self.assertTrue(score(65535,0,1,"65535,0,65536,1")["trace_correct"])
    def test_score_final_not_trace(self):
        r=score(65535,0,1,"1,0,65536,1")
        self.assertTrue(r["final_correct"]);self.assertFalse(r["trace_correct"])
        self.assertEqual(r["first_wrong_field"],"low_x")
    def test_score_format_strict(self):
        for val in ("1","65535,0,65536,01","65535,0,65536,1,0","65535,0,65536,١",None):
            self.assertFalse(score(65535,0,1,val)["format_ok"])
    def test_example_not_admission(self):
        r=example(1,2,1)
        self.assertEqual(r["messages"][-1]["content"],"1,2,4,0")
        self.assertEqual(r["operand_key"],[1,2,1])

if __name__=="__main__":unittest.main()
