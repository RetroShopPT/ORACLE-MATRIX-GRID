import unittest
from gateway_ccr46 import ccr_trace,decompose,question,parse,wrap,FORMS
class TestCCR(unittest.TestCase):
    def test_examples(self):
        for label,x,y,cc,want in (
            ("ADD.B D1,D0",127,1,0,10),("ADD.B D1,D0",255,1,0,21),
            ("SUB.B D1,D0",0,1,0,25),("CMP.B D1,D0",0,1,0,9),
            ("CMP.B D1,D0",0,1,16,25),("ADDX.B D1,D0",255,0,20,21),
            ("ADDX.B D1,D0",255,0,16,17),("ASL.B #1,D0",64,0,0,10),
            ("ROL.B #1,D0",128,0,16,17),("ROXR.B #1,D0",0,0,16,8),
            ("EXT.W D0",128,0,16,24),("CLR.L D0",123,0,16,20)):
            self.assertEqual(ccr_trace(question(label,x,y,cc))["answer"],str(want))
            for i,f in enumerate("XNZVC"):
                self.assertEqual(ccr_trace(question(label,x,y,cc,f))["answer"],str((want>>(4-i))&1))
    def test_reject(self):
        q=question("ADD.B D1,D0",1,2,0)
        for bad in (None,1,q+"\n",q+" explain",question("ADD.B D1,D0",2**32,0,0),
            question("ADD.B D1,D0",1,2,32),question("ADD.B D1,D0",1,2,0,"P"),
            q.replace("68000","68020"),q.replace("ADD.B","ADDI.B"),q.replace("D1,D0","D0,D1")):
            self.assertIsNone(parse(bad))
    def test_admission(self):
        class G:
            MODE="windows";AUTO="auto"
            def route(self,*a):return "fallback"
        g=G();q=question("ADD.B D1,D0",127,1,0)
        b=dict(model="auto",messages=[dict(role="user",content=q)],stream=False)
        self.assertEqual(wrap(g,lambda:True)(b,q,128),("10","verified-ccr","stop"))
        for gate in (lambda:False,lambda:1):
            self.assertEqual(wrap(g,gate)(b,q,128),"fallback")
        def bad():raise RuntimeError()
        self.assertEqual(wrap(g,bad)(b,q,128),"fallback")
        self.assertEqual(wrap(g,lambda:True)(b,q,64),"fallback")
        self.assertEqual(wrap(g,lambda:True)({**b,"temperature":0},q,128),"fallback")
        self.assertEqual(wrap(g,lambda:True)({**b,"stream":"false"},q,128),"fallback")
    def test_forms(self):self.assertEqual(len(FORMS),100)
if __name__=="__main__":unittest.main()
