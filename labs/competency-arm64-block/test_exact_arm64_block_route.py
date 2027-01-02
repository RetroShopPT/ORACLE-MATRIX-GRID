"""Public synthetic unit cases only; no private holdout or model inference."""
import unittest
from types import SimpleNamespace
from block import prompt
from exact_arm64_block_route import answer, wrap

class RouteTests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.gw=SimpleNamespace(MODE="windows",AUTO="auto",route=self.fallback)
        self.q=prompt(0xffffffff, 2)
        self.b={"model":"auto","messages":[{"role":"user","content":self.q}],"max_tokens":24}
        self.route=wrap(self.gw,lambda:True)
    def fallback(self,*a):
        self.calls.append(a)
        return ("FALLBACK","test","stop")
    def check_fallback(self,b=None,q=None,n=24,route=None):
        args=(self.b if b is None else b,self.q if q is None else q,n,None,123)
        before=len(self.calls)
        self.assertEqual((route or self.route)(*args),("FALLBACK","test","stop"))
        self.assertEqual(self.calls[before:],[args])
    def test_exact_carry(self):
        self.assertEqual(self.route(self.b,self.q,24),("3","verified-knowledge","stop"))
        self.assertFalse(self.calls)
    def test_zero_and_unsigned(self):
        self.assertEqual(answer(prompt(0,0)),"0")
        self.assertEqual(answer(prompt(0xffffffff,0)),"4294967295")
    def test_same_grammar_stream(self):
        self.assertEqual(self.route(dict(self.b,stream=True),self.q,24)[0],"3")
    def test_malformed(self):
        for q in (self.q+" Explain.",self.q+"\n",self.q.replace("add","adds"),
                  self.q.replace("eor","xor"),self.q.replace("w0","x0"),
                  self.q.replace("4294967295","4294967296"),
                  self.q.replace("W1=2","W1=02"),self.q.replace("W1=2","W1=٢"),
                  self.q.replace("W1=2","W1=-2"),self.q.replace("W1=2","W1=0x2"),
                  self.q.replace("; eor w0,w0,w1;",".")):
            with self.subTest(q=q):
                self.assertIsNone(answer(q))
                self.check_fallback(dict(self.b,messages=[{"role":"user","content":q}]),q)
    def test_controls(self):
        for b,n in ((dict(self.b,model="expert"),24),(dict(self.b,temperature=0),24),
                    (dict(self.b,stream=1),24),(dict(self.b,max_tokens=23),23),
                    (dict(self.b,max_tokens=513),512),(dict(self.b,max_tokens=25),24),
                    (dict(self.b,max_tokens=True),24),(dict(self.b,max_tokens=24),True),
                    (dict(self.b,messages=[{"role":"assistant","content":self.q}]),24),
                    (dict(self.b,messages=[{"role":"system","content":"JSON"},*self.b["messages"]]),24),
                    (dict(self.b,messages=[{"role":"user","content":"different"}]),24)):
            with self.subTest(b=b,n=n):self.check_fallback(b,n=n)
    def test_not_windows(self):
        self.gw.MODE="mac";self.check_fallback()
    def test_denied(self):
        for policy in (lambda:False,lambda:None,lambda:1):
            self.check_fallback(route=wrap(self.gw,policy))
    def test_admission_error(self):
        def error():raise RuntimeError("gate unavailable")
        self.check_fallback(route=wrap(self.gw,error))
    def test_no_mutation(self):
        before=self.b.copy()
        self.route(self.b,self.q,24)
        self.assertEqual(self.b,before)
        self.assertEqual(self.gw.route,self.fallback)
    def test_ineligible_does_not_consult_gate(self):
        gate_calls=[]
        r=wrap(self.gw,lambda:gate_calls.append(True))
        self.check_fallback(dict(self.b,temperature=0),route=r)
        self.assertFalse(gate_calls)
    def test_previous_routes_delegate_unchanged(self):
        for q in ("What is the unsigned low byte (least significant 8 bits) of 256?",
                  "MC68000: MOVE.B D1,D0. D0=0x00000000, D1=0x00000080, CCR=0x10. Final D0 and CCR?",
                  "W0=1, W1=2. add w0,w0,w1. Unsigned W0?"):
            self.check_fallback(dict(self.b,messages=[{"role":"user","content":q}]),q)
if __name__=="__main__":unittest.main()
