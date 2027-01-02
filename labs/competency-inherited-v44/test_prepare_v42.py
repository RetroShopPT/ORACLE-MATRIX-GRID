import hashlib
import json
import unittest
from prepare_v42 import projection,batch_from_bank,move_tuple_keys
class ProjectionTests(unittest.TestCase):
    def key(self,p):
        return projection(p,lambda q:None,lambda r:None)
    def test_extract_unused_bits(self):
        self.assertEqual(self.key("Extract bits 7..4 inclusive of 240 (LSB=0)."),
                         self.key("Extract bits 7..4 inclusive of 1008 (LSB=0)."))
    def test_merge_discarded_bits(self):
        self.assertEqual(self.key("Replace bits 7..4 of 240 with low nibble of 2 (LSB=0)."),
                         self.key("Replace bits 7..4 of 0 with low nibble of 18 (LSB=0)."))
        self.assertNotEqual(self.key("Replace bits 7..4 of 1 with low nibble of 2 (LSB=0)."),
                            self.key("Replace bits 7..4 of 0 with low nibble of 18 (LSB=0)."))
    def test_invalid_ranges(self):
        self.assertIsNone(self.key("Replace bits 8..4 of 1 with low nibble of 2 (LSB=0)."))
        self.assertIsNone(self.key("Extract bits 33..30 inclusive of 240 (LSB=0)."))
    def test_cross_move(self):
        self.assertEqual(projection("alternative",lambda q:None,
            lambda r:("m68k","move.b-full",0x1200,0x33)), (10,0x1200,0x33))
    def test_move_tuple_keys(self):
        self.assertEqual(move_tuple_keys([[0x1234,0x5612,4],[0x12ff,0x9912,8]]),
                         {(10,0x1200,0x12)})
        with self.assertRaises(ValueError):move_tuple_keys([[True,1,2]])
    def test_mutated_bank_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified bank"):
            batch_from_bank({"bank_sha256":"0"*64},b"changed",[],lambda p:None)

if __name__=="__main__":unittest.main()
