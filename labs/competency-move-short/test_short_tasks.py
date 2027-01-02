import unittest
from short_tasks import parse,compose,assess,byte_prompt,ccr_prompt
class TestShortTasks(unittest.TestCase):
    def test_strict(self):
        for x in ("ABCD","A","00\n01","value 00","-1","",None):self.assertIsNone(parse(x,255))
        self.assertEqual(parse(" 0xAf\n",255),175)
        self.assertIsNone(parse("20",31))
    def test_zero(self):self.assertEqual(compose(0x12345678,0,20),(0x12345600,20))
    def test_sign(self):self.assertEqual(compose(0xff0000ff,128,8),(0xff000080,8))
    def test_invalid(self):
        for b,c in ((None,0),(0,None),(256,0),(0,32),(True,0),(0,-1)):self.assertIsNone(compose(0,b,c))
        with self.assertRaises(ValueError):compose(-1,0,0)
    def test_no_repair(self):
        rows=[(0x12345678,0xface0080,16)]*4
        stats,flags=assess(rows,["80","00","80","80"],["18","18","00","invalid"],[(0x12345680,24)]*4)
        self.assertEqual(flags,[True,False,False,False])
        self.assertEqual([stats[k] for k in ("byte_correct","ccr_correct","full","format_invalid","numeric_error","upper_preserved")],[3,2,1,1,2,3])
    def test_all_bytes(self):
        for low in range(256):
            for cc in range(32):
                cr=(cc&16)|(8 if low&128 else 0)|(4 if low==0 else 0)
                self.assertEqual(compose(0xabcdef00,parse(f"{low:02X}",255),parse(f"{cr:02X}",31)),(0xabcdef00|low,cr))
    def test_prompts(self):
        self.assertEqual(byte_prompt(0,0x12345678,0),"Low byte of 0x12345678?")
        self.assertIn("D1=0x12345678",ccr_prompt(0,0x12345678,16))
        self.assertIn("CCR=0x10",ccr_prompt(0,0x12345678,16))
    def test_length(self):
        with self.assertRaises(ValueError):assess([],["00"],[],[])
if __name__=="__main__":unittest.main()
