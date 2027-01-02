import unittest
from projection42 import key, normalized
class ProjectionTests(unittest.TestCase):
 def test_endian_ignores_high(self):
  q=lambda x:f"Store {x} as big endian uint32. Read bytes 2,3 as little endian uint16 (zero based)."
  self.assertEqual(key(q(1)),key("M68K: "+q(65537)))
 def test_move(self):
  self.assertEqual(key("M68K: D0=256, D1=2. MOVE.B D1,D0. Unsigned D0?"),key("D0=511, D1=258. MOVE.B D1,D0. Unsigned D0?"))
 def test_ring(self):
  self.assertEqual(key("Ring capacity 16, one empty slot. Read index=17 modulo capacity, write index=8 modulo capacity. Free slots?"),key("Ring capacity 16, one empty slot. Read index=1 modulo capacity, write index=24 modulo capacity. Free slots?"))
 def test_unknown(self):
  self.assertIsNone(key("explain M68K: D0=256, D1=2. MOVE.B D1,D0. Unsigned D0?"))
 def test_distinct_inputs(self):
  self.assertNotEqual(key("Rotate low 16 bits of 1 left 1 within 16 bits."),key("Rotate low 16 bits of 1 left 2 within 16 bits."))
 def test_prefix(self):
  self.assertEqual(normalized("NEO68K clock: 1 internal cycles"),"NEO68K clock: 1 internal cycles")
if __name__=="__main__":unittest.main()
