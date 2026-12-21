import unittest
from gateway_trace45 import parse, translated_trace, wrap
from trace_tool import OPS

def question(i,x,y,cpu=68000):
    return f"NEO{cpu} {OPS['D'][i]} (D0=w0, D1=w1). Ignore flags. w0={x}, w1={y}. After {OPS['W'][i]} unsigned w0?"

class Tests(unittest.TestCase):
    def test_numeric(self):
        for i,w in enumerate((0,4294967294,1,4294967295,4294967294,4294967295,4294967041,4294901761,4294967295,0)):
            self.assertEqual(translated_trace(question(i,4294967295,1))["answer"],str(w))
    def test_invalid(self):
        q=question(0,1,2)
        for bad in (None,123,q+"\n",q+" explain",q.replace("NEO68000","NEO68080"),q.replace("Ignore flags.","Include flags."),q.replace("add w0","sub w0"),question(0,2**32,1),q.replace("unsigned w0?","unsigned w1?")):
            self.assertIsNone(parse(bad))
    def test_admission(self):
        class G:
            MODE="windows";AUTO="auto"
            def route(self,*args):return "fallback"
        g=G();q=question(0,1,2)
        b=dict(model="auto",messages=[dict(role="user",content=q)],stream=False)
        self.assertEqual(wrap(g,lambda:True)(b,q,128),("3","verified-translation","stop"))
        self.assertEqual(wrap(g,lambda:False)(b,q,128),"fallback")
        self.assertEqual(wrap(g,lambda:1)(b,q,128),"fallback")
        def bad():raise RuntimeError()
        self.assertEqual(wrap(g,bad)(b,q,128),"fallback")
        self.assertEqual(wrap(g,lambda:True)({**b,"temperature":0},q,128),"fallback")
        self.assertEqual(wrap(g,lambda:True)(b,q,64),"fallback")
        self.assertEqual(wrap(g,lambda:True)({**b,"stream":"false"},q,128),"fallback")

if __name__=="__main__":unittest.main()
