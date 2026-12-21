import unittest
from trace44 import trace44,batch44

class Trace44Tests(unittest.TestCase):
    def answer(self,q,want):
        self.assertEqual(trace44("MC68000: "+q),
                         dict(answer=str(want),complete=True,generation_performed=False))
    def test_move_preserves_upper_bits(self):
        self.answer("MOVE.B D1,D0. D0=305419896, D1=4294967295. Unsigned D0?",0x123456ff)
    def test_carry_borrow(self):
        for x,y,c,b in [(255,1,1,0),(0,1,0,1),(255,0,0,0),(1,255,1,1)]:
            self.answer(f"ADD.B D1,D0. D0={x}, D1={y}. Carry bit C?",c)
            self.answer(f"SUB.B D1,D0. D0={x}, D1={y}. Borrow bit C?",b)
    def test_sign_extension(self):
        self.answer("EXT.W D0 with D0=128. Low word unsigned?",0xff80)
        self.answer("EXT.W D0 with D0=127. Low word unsigned?",127)
        self.answer("TST.B D0 with D0=128. Negative bit N?",1)
        self.answer("TST.B D0 with D0=256. Negative bit N?",0)
    def test_word_and_byte_order(self):
        self.answer("SWAP D0 with D0=305419896. New low word?",0x1234)
        self.answer("MOVE.L D0,(A0) with D0=305419896. First byte at aligned A0?",0x12)
        self.answer("AND.W D1,D0 with D0=65535, D1=65536. Low word unsigned?",0)
    def test_shifts(self):
        self.answer("LSR.W #1,D0 with D0=65535. New carry bit?",1)
        self.answer("ROL.B #1,D0 with D0=128. Low byte unsigned?",1)
        self.answer("ROL.B #1,D0 with D0=255. Low byte unsigned?",255)
    def test_exact_grammar(self):
        q="MC68000: TST.B D0 with D0=128. Negative bit N?"
        for bad in (q+"\n",q+" explain",q.replace("128","4294967296"),q.replace("128","-1"),
                    q.replace("MC68000","MC68010"),q.replace("Negative bit N","Zero bit Z"),None):
            self.assertIsNone(trace44(bad))
    def test_batch_and_pause(self):
        q="MC68000: EXT.W D0 with D0=255. Low word unsigned?"
        self.assertEqual(batch44([q,q],lambda:True),[dict(status="answered",answer="65535")]*2)
        self.assertEqual(batch44([q,q],lambda:False),[dict(status="deferred")]*2)

if __name__=="__main__":unittest.main()
