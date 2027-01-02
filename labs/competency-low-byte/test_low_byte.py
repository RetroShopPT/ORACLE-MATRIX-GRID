import subprocess
import sys
import unittest
from pathlib import Path
from low_byte import prompt,tool,parse,compare
ROOT=Path(__file__).parent
WORDS=[h*256+b for h in (0,1,127,255,256,65535,65536,16777215) for b in range(256)]

class LowByte(unittest.TestCase):
    def test_independent_c(self):
        path=ROOT/("reference_low_byte.exe" if sys.platform=="win32" else "reference_low_byte")
        c=list(map(int,subprocess.check_output([str(path.resolve())],input="".join(f"{w}\n" for w in WORDS).encode(),timeout=15).splitlines()))
        self.assertEqual(len(c),2048)
        for rep in ("decimal","hex"):
            self.assertEqual([tool(prompt(w,rep)) for w in WORDS],c)
    def test_boundaries(self):
        for w,b in ((0,0),(255,255),(256,0),(0xffffffff,255),(0x80000080,128)):
            for rep in ("decimal","hex"):self.assertEqual(tool(prompt(w,rep)),b)
    def test_unsupported(self):
        for q in ("",prompt(0,"decimal")+" explain",prompt(0,"decimal").replace("0?","4294967296?"),prompt(0,"decimal").replace("0?","-1?"),prompt(0,"hex").replace("00000000","000000000")):
            with self.assertRaises(ValueError):tool(q)
        for w in (-1,2**32,True,1.0):
            with self.assertRaises(ValueError):prompt(w,"decimal")
    def test_output_format(self):
        for x in ("-1","256","0xFF","001","1e2","5\n6","True","255 bytes",None,"1"*65):
            self.assertIsNone(parse(x))
        self.assertEqual(parse(" 255\n"),255)
        self.assertEqual(parse("0"),0)
    def test_paired(self):
        r=compare([256,271,511],["0","16","255"],["1","15","255"])
        self.assertEqual((r["decimal_correct"],r["hex_correct"],r["gains"],r["regressions"],r["both_correct"]),(2,2,1,1,1))
        with self.assertRaises(ValueError):compare([0,0],["0","0"],["0","0"])
        with self.assertRaises(ValueError):compare([0],[],["0"])
if __name__=="__main__":unittest.main()
