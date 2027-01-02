import unittest
from paired_run import terminal,run_pairs

class TestTerminal(unittest.TestCase):
    def test_eos_and_padding(self):
        self.assertEqual(terminal([7,9,0,0],[9],0,4),([7],True,2))
        self.assertEqual(terminal([7,9,9,9],[9],9,4),([7],True,2))
        self.assertEqual(terminal([9],[9],0,4),([],True,1))
        self.assertEqual(terminal([7,8,7,9],[9],0,4),([7,8,7],True,4))
    def test_no_eos(self):
        self.assertEqual(terminal([7,8,8,8],[9],0,4),([7,8,8,8],False,4))
        self.assertEqual(terminal([7],[9],0,4),([7],False,1))
    def test_invalid(self):
        for seq in ([7,9,8],[],[7,True],[7]*5):
            with self.assertRaises(ValueError):terminal(seq,[9],0,4)
        with self.assertRaises(ValueError):terminal([7],[],0,4)

class TestPair(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(id=str(i),prompt="q"+str(i),family="translate" if i<4 else "execute",answer="1")
                   for i in range(9)]
        self.calls=[]
    def gen(self,v,p):
        self.calls.append((v,p))
        return [dict(text="1",complete=v=="candidate" or q!="q0") for q in p],dict(total_ms=2,first_step_ms=1,tokens=len(p))
    def test_paired(self):
        x=run_pairs(self.rows,self.gen,lambda:None)
        self.assertEqual([x[0] for x in self.calls],["baseline","candidate","candidate","baseline","baseline","candidate"])
        for i in range(0,6,2):self.assertEqual(self.calls[i][1],self.calls[i+1][1])
        self.assertEqual(x["scores"]["translate"]["baseline"],3)
        self.assertEqual(x["scores"]["translate"]["gains"],1)
        self.assertEqual(x["scores"]["execute"]["candidate"],5)
        self.assertEqual(x["timing"]["candidate"]["batches"],3)
    def test_partial(self):
        def g(v,p):return [],dict(total_ms=2,first_step_ms=1,tokens=1)
        with self.assertRaises(ValueError):run_pairs(self.rows,g,lambda:None)
    def test_interrupt_and_metrics(self):
        def check():
            if self.calls:raise RuntimeError("gate changed")
        with self.assertRaises(RuntimeError):run_pairs(self.rows,self.gen,check)
        def g(v,p):return [dict(text="1",complete=True) for _ in p],dict(total_ms=2,first_step_ms=3,tokens=1)
        with self.assertRaises(ValueError):run_pairs(self.rows,g,lambda:None)
        with self.assertRaises(ValueError):run_pairs(self.rows+self.rows[:1],self.gen,lambda:None)

if __name__=="__main__":unittest.main()
