import unittest
from types import SimpleNamespace
from exact_move_byte_route import answer,wrap
from exact_low_byte_route import wrap as wrap_low,PREFIX
from move_byte import prompt,solve
class TestMoveRoute(unittest.TestCase):
    def setUp(self):
        self.q=prompt(0xffffffff,0xdeadbe00,31)
        self.b=dict(model="auto",messages=[dict(role="user",content=self.q)],max_tokens=24,stream=False)
        self.calls=[]
        def fallback(*a):self.calls.append(a);return "fallback","sentinel","stop"
        self.g=SimpleNamespace(MODE="windows",AUTO="auto",route=fallback)
        self.enabled=True;self.r=wrap(self.g,lambda:self.enabled)
    def test_zero_and_sign(self):
        self.assertEqual(answer(self.q),"D0=FFFFFF00 CCR=14")
        self.assertEqual(answer(prompt(0x12345600,0xabcdef80,0)),"D0=12345680 CCR=08")
    def test_all_bytes_flags(self):
        for byte in range(256):
            for cc in range(32):
                d=(0x9abcde00|((byte+cc)&255));s=0x12345600|byte
                dr,cr=solve(d,s,cc)
                self.assertEqual(answer(prompt(d,s,cc)),f"D0={dr:08X} CCR={cr:02X}")
    def test_reject_grammar(self):
        for q in (None,42,self.q+" Explain.",self.q+"\n",self.q.replace("0xFF","0xff"),self.q.replace("CCR=0x1F","CCR=0x20"),self.q.replace("D1,D0","D0,D1"),self.q.replace("MOVE.B","MOVE.W"),self.q.replace("MC68000","MC68020"),self.q.replace("D0=0x","D0=-0x"),self.q.replace("Final D0 and CCR?","Final CCR?"),self.q.replace("0xFFFFFFFF","0xFFFFFFFFF"),self.q.replace("D1=0xDEADBE00","D1=0xDEADBЕ00")):
            self.assertIsNone(answer(q),repr(q))
    def test_gate_off(self):
        self.enabled=False;self.assertEqual(self.r(self.b,self.q,24)[0],"fallback")
    def test_contract(self):
        self.assertEqual(self.r(self.b,self.q,24),("D0=FFFFFF00 CCR=14","verified-knowledge","stop"))
        for k,v in (("model","expert"),("max_tokens",23),("max_tokens",25),("max_tokens",True),("stream",1),("temperature",0),("messages",self.b["messages"]+[{"role":"assistant","content":"x"}]),("messages",[{"role":"system","content":"x"},*self.b["messages"]]),("messages",[{"role":"user","content":self.q,"name":"x"}])):
            b=dict(self.b);b[k]=v
            self.assertEqual(self.r(b,self.q,24)[0],"fallback")
        self.assertEqual(self.r(self.b,self.q,23)[0],"fallback")
        self.g.MODE="mac";self.assertEqual(self.r(self.b,self.q,24)[0],"fallback")
    def test_preserve_low_byte_and_fallback(self):
        self.g.route=wrap_low(self.g,lambda:True)
        combined=wrap(self.g,lambda:True)
        q=PREFIX+"256?"
        b=dict(self.b,messages=[{"role":"user","content":q}],max_tokens=16)
        self.assertEqual(combined(b,q,16),("0","verified-knowledge","stop"))
        self.assertEqual(combined(self.b,self.q,24)[0],"D0=FFFFFF00 CCR=14")
        self.assertEqual(combined(self.b,"unrelated",24)[0],"fallback")
if __name__=="__main__":unittest.main()
