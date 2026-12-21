import tempfile
import unittest
from pathlib import Path
import torch
import checkpoint45 as cp
from qlora_recovery45 import tokens,prune,POLICY

class TestMicro(unittest.TestCase):
    def test_tokens(self):
        a=[tokens(i) for i in range(POLICY["steps"])]
        self.assertEqual(len({tuple(map(tuple,x)) for x in a}),4)
        self.assertTrue(all(len(x)==2 and all(len(r)==32 for r in x) for x in a))
    def test_bounded_retention(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);m=torch.nn.Linear(2,2);o=torch.optim.AdamW(m.parameters())
            for i in range(1,5):
                p=cp.save(root,{"synthetic":True},m,o,[0.]*i,4);prune(root,p)
            self.assertEqual(sorted(x.name for x in root.iterdir()),["step-00000003","step-00000004"])
            self.assertEqual(len(cp.restore(root,{"synthetic":True},m,o,4)),4)
    def test_bad_latest_keeps_prior(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);m=torch.nn.Linear(2,2);o=torch.optim.AdamW(m.parameters())
            for i in range(1,4):p=cp.save(root,{},m,o,[0.]*i,4)
            with (p/"state.pt").open("ab") as f:f.write(b"x")
            with self.assertRaises(ValueError):prune(root,p)
            self.assertEqual(len(list(root.iterdir())),3)

if __name__=="__main__":unittest.main()
