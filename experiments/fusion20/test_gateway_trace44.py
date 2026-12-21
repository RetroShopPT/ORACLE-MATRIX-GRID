import unittest
from types import SimpleNamespace
from gateway_trace44 import wrap
Q="MC68000: EXT.W D0 with D0=128. Low word unsigned?"
def body(q=Q,**changes):
    b={"model":"auto","messages":[{"role":"user","content":q}],"max_tokens":256,"stream":False}
    b.update(changes)
    return b
class Test(unittest.TestCase):
    def setUp(self):
        self.calls=0;self.g=SimpleNamespace(AUTO="auto",MODE="windows",route=lambda *a:("fallback","test","stop"))
    def yes(self):
        self.calls+=1;return True
    def test_exact(self):
        r=wrap(self.g,self.yes)
        self.assertEqual(r(body(),Q,256),("65408","verified-knowledge","stop"))
        self.assertEqual(self.calls,1)
    def test_miss_has_no_gate_io(self):
        r=wrap(self.g,self.yes)
        for q in (Q+"\n",Q+" explain","O que significa a flag C no 68000?","unrelated"):
            self.assertEqual(r(body(q),q,256)[0],"fallback")
        self.assertEqual(self.calls,0)
    def test_ineligible(self):
        r=wrap(self.g,self.yes)
        for b,n in ((body(temperature=0),256),(body(),64),(body(model="expert"),256),
             (body(messages=[{"role":"system","content":"JSON"},{"role":"user","content":Q}]),256)):
            self.assertEqual(r(b,Q,n)[0],"fallback")
        self.g.MODE="mac"
        self.assertEqual(r(body(),Q,256)[0],"fallback")
        self.assertEqual(self.calls,0)
    def test_fails_closed(self):
        for allowed in (lambda:False,lambda:1,lambda:(_ for _ in ()).throw(OSError("gate"))):
            self.assertEqual(wrap(self.g,allowed)(body(),Q,256)[0],"fallback")
    def test_fallback_composition(self):
        called=[]
        def fallback(*a):called.append(a);return ("existing","test","stop")
        r=wrap(self.g,self.yes,fallback)
        b=body("other")
        self.assertEqual(r(b,"other",256,"handler",3)[0],"existing")
        self.assertEqual(called,[(b,"other",256,"handler",3)])
if __name__=="__main__":unittest.main()
