import unittest
from differential import reference
from carry16 import operand_key,steps
from freeze_and_compare import choose,digest,compare

def batch(q,*,lookup,allowed,workers):
    out=[]
    for p in q:
        if not allowed():out.append({"status":"deferred"});continue
        a=lookup(p)
        out.append({"status":"answered","answer":a["answer"]} if a else {"status":"unresolved"})
    return out

class FreezeTests(unittest.TestCase):
    def test_reference_json_operands(self):
        self.assertEqual(reference([[65535,0,1],[0,0,0]]),["65535,0,65536,1","0,0,0,0"])
    def test_stratified_disjoint(self):
        rows=choose(8,set(),set())
        keys={operand_key(*r["operands"]) for r in rows}
        self.assertEqual(len(keys),24)
        self.assertEqual({k:sum(r["bin"]==k for r in rows) for k in {r["bin"] for r in rows}},
                         {k:6 for k in {r["bin"] for r in rows}})
        self.assertFalse(keys & {operand_key(*r["operands"]) for r in choose(8,keys,set())})
    def test_compare_contract(self):
        rows=choose(8,set(),set());f={"admitted":False,"rows":rows,"holdout_sha256":digest(rows)}
        r=compare(f,batch,lambda q:None,lambda:True,lambda:None,rounds=2)
        self.assertEqual(r["scores"]["baseline"]["correct"],0)
        self.assertEqual(r["scores"]["candidate"]["correct"],24)
        self.assertEqual(r["denied_controls"],2)
        self.assertEqual(r["fallback_controls"],5)
    def test_mutated_holdout(self):
        rows=choose(8,set(),set());f={"admitted":False,"rows":rows,"holdout_sha256":digest(rows)}
        rows[0]["answer"]="wrong"
        with self.assertRaisesRegex(ValueError,"holdout changed"):
            compare(f,batch,lambda q:None,lambda:True,lambda:None)
    def test_deferred_not_success(self):
        rows=choose(8,set(),set());f={"admitted":False,"rows":rows,"holdout_sha256":digest(rows)}
        with self.assertRaisesRegex(RuntimeError,"not completed"):
            compare(f,batch,lambda q:None,lambda:False,lambda:None)
if __name__=="__main__":unittest.main()
