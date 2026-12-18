import unittest
from curriculum import rows,audit,score,verdict,DOMAINS
class CurriculumTests(unittest.TestCase):
 def test_deterministic(self):self.assertEqual(audit(rows()),audit(rows()))
 def test_domains(self):self.assertEqual(set(x["domain"] for x in rows()),set(DOMAINS))
 def test_reference(self):
    for r in rows():
        a,b=r["a"],r["b"]
        expected={"C++":sum(1<<i for i in range(8) if bool(a&(1<<i))!=bool(b&(1<<i))),"Python":divmod(3*a+b,97)[1],"ARM64":2*(a+b),"Verilog":divmod(a+b,256)[1],"FPGA":divmod(a+3*b,256)[1]}[r["domain"]]
        self.assertEqual(int(r["answer"]),expected)
 def test_accept_requires_nonregression(self):
    data=[r for r in rows() if r["split"]!="train"]
    base=[False]*len(data);cand=[True]*len(data)
    self.assertTrue(verdict(data,base,cand)["accepted_experimental"])
    self.assertFalse(verdict(data,cand,base)["accepted_experimental"])
    self.assertFalse(verdict(data,cand,cand)["accepted_experimental"])
 def test_strict(self):self.assertEqual(score([{"answer":"42"}],["42."]),[False])
