import unittest,subprocess,sys
from pathlib import Path
from signed_displacement import steps,key,prompt
class Competency(unittest.TestCase):
 def test_boundaries(self):
  self.assertEqual(steps(0,255),dict(low_byte=255,signed_displacement=-1,unwrapped=-1,result=16777215))
  self.assertEqual(steps(16777215,1)["result"],0)
  self.assertEqual(steps(128,128)["result"],0)
  self.assertEqual(steps(0,127)["result"],127)
  self.assertEqual(steps(123,256)["result"],123)
 def test_equivalent_inputs(self):
  self.assertEqual(key(prompt(100,255)),key(prompt(100+2**24,511)))
 def test_unknown_and_invalid(self):
  self.assertIsNone(key("explain "+prompt(0,255)))
  self.assertIsNone(key("PC after fetch=4294967296. Add signed 8-bit displacement encoded by low byte of 1. Wrap to 24 bits."))
  for value in (-1,2**32,True,1.2):
   with self.assertRaises(ValueError):steps(value,2)
 def test_independent_c_all_offsets(self):
  pcs=(0,1,127,128,255,2**24-129,2**24-1,2**32-1)
  cases=[(pc,b+256*7) for pc in pcs for b in range(256)]
  exe=Path(__file__).parent/("reference.exe" if sys.platform=="win32" else "reference")
  got=subprocess.check_output([str(exe.resolve())],input="".join(f"{p} {e}\n" for p,e in cases).encode(),timeout=10).decode().splitlines()
  self.assertEqual(got,[str(steps(p,e)["result"]) for p,e in cases])
if __name__=="__main__":unittest.main()
