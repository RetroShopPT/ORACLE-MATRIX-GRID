import unittest
from move_byte import solve,key,parse,diagnostic,prompt
class Tests(unittest.TestCase):
    def test_move_nonzero_negative(self):self.assertEqual(solve(0x7f123400,0xdeadbe80,31),(0x7f123480,24))
    def test_zero_only_lowbyte(self):self.assertEqual(solve(0x123456ff,0xffff0000,15),(0x12345600,4))
    def test_positive_x(self):self.assertEqual(solve(0xf01234ee,0x0100007f,31),(0xf012347f,16))
    def test_alias_semantics(self):self.assertEqual(solve(0xabcdef80,0xabcdef80,0),(0xabcdef80,8))
    def test_all_bytes_flags(self):
        for b in range(256):
            for cc in range(32):
                d=0x923456FF;s=0x98765400+b
                self.assertEqual(solve(d,s,cc),(0x92345600+b,(cc//16)*16+(8 if b>=128 else 0)+(4 if b==0 else 0)))
    def test_projection(self):self.assertEqual(key(0x12345600,0xABCDEF80,0),key(0x123456ff,0x80,31))
    def test_invalid(self):
        for a in ((-1,0,0),(0,2**32,0),(0,0,32),(True,0,0)):
            with self.assertRaises(ValueError):solve(*a)
    def test_parse(self):
        self.assertEqual(parse("D0=ABCDEF80 CCR=08"),(0xabcdef80,8))
        self.assertIsNone(parse("D0=80 CCR=08"))
    def test_diagnostics(self):
        r,full=diagnostic([(0xabcdef00,128,16),(0,0,0)],["D0=ABCDEF80 CCR=18","unparseable"])
        self.assertEqual((r["full"],r["format_invalid"],r["upper_preserved"],r["ccr"],full),(1,1,1,1,[True,False]))
if __name__=="__main__":unittest.main()
