import unittest
from operand_overlap import operand_key, overlap, verified_batch

def row(p): return {"prompt":p}

class AuditTests(unittest.TestCase):
    def test_move_equivalence(self):
        a=row("MC68000: MOVE.B D1,D0. D0=257, D1=260. Unsigned D0?")
        b=row("D0=297, D1=4. MOVE.B D1,D0. Unsigned D0?")
        self.assertEqual(operand_key(a),operand_key(b))
        self.assertEqual(overlap([a],[b])["exact_hits"],0)
        self.assertEqual(overlap([a],[b])["projected_hits"],1)
    def test_different_relevant_bits(self):
        a=row("MC68000: ADD.B D1,D0. D0=257, D1=260. Carry bit C?")
        b=row("MC68000: ADD.B D1,D0. D0=258, D1=260. Carry bit C?")
        self.assertNotEqual(operand_key(a),operand_key(b))
    def test_distinct_question(self):
        a=row("MC68000: TST.B D0 with D0=257. Negative bit N?")
        b=row("MC68000: EXT.W D0 with D0=257. Low word unsigned?")
        self.assertNotEqual(operand_key(a),operand_key(b))
    def test_and_word(self):
        a=row("MC68000: AND.W D1,D0 with D0=65537, D1=65540. Low word unsigned?")
        b=row("MC68000: AND.W D1,D0 with D0=1, D1=4. Low word unsigned?")
        self.assertIsNotNone(operand_key(a))
        self.assertEqual(operand_key(a),operand_key(b))
    def test_unknown_not_matched(self):
        a=row("unknown prompt")
        self.assertEqual(overlap([a],[a])["projected_hits"],0)
        self.assertEqual(overlap([a],[a])["target_recognized"],0)
        self.assertEqual(overlap([a],[a])["exact_hits"],1)
    def test_arm_ignored_low_bits(self):
        a=row("W0=257, W1=260. bfi w0,w1,#0,#8. Unsigned W0?")
        b=row("W0=297, W1=4. bfi w0,w1,#0,#8. Unsigned W0?")
        self.assertEqual(operand_key(a),operand_key(b))
    def test_unverified_fails_closed(self):
        r=dict(curriculum_generation=10001,continuous_shard=22,domain="m68k",bank_sha256="wrong")
        with self.assertRaises(ValueError): verified_batch(r,lambda *a:("right",{}))
if __name__=="__main__": unittest.main()
