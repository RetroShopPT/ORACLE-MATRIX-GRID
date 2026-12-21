"""CPU-only synthetic LoRA/AdamW checkpoint benchmark, no model or dataset."""
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import tempfile
import time
import unittest
import torch
from checkpoint45 import save, restore

torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)
TOTAL=42
IDENTITY={"trial":"synthetic-v1","base":"fixed-seed-123","order":"sequential-42",
          "optimizer":"AdamW lr=.005","torch":str(torch.__version__), "device":"cpu"}
class Tiny(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer("base", torch.randn(8,8))
        self.a=torch.nn.Parameter(torch.randn(8,4)*.1)
        self.b=torch.nn.Parameter(torch.zeros(4,8))
    def forward(self,x):
        return x@self.base + torch.nn.functional.dropout(x@self.a,p=.2,training=True)@self.b

def make():
    random.seed(123);torch.manual_seed(123)
    m=Tiny();o=torch.optim.AdamW(m.parameters(),lr=.005)
    return m,o

def run(m,o,losses,stop,root=None,gate=lambda:None):
    for i in range(len(losses),stop):
        gate()
        x=torch.arange(16,dtype=torch.float32).reshape(2,8)*.015+i*.001
        y=x*.3+random.random()*.01
        o.zero_grad(set_to_none=True)
        loss=(m(x)-y).square().mean()
        loss.backward();o.step();losses.append(loss.item())
        if root is not None: save(root,IDENTITY,m,o,losses,TOTAL)
    return losses

def snapshot(m,o,losses):
    return {"m":m.state_dict(),"o":o.state_dict(),"losses":losses,
            "python":random.random(),"torch":torch.rand(8)}

def equal(a,b):
    if isinstance(a,torch.Tensor):return isinstance(b,torch.Tensor) and torch.equal(a,b)
    if isinstance(a,dict):return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,(list,tuple)):return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    return a==b

class TestCheckpoint(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.m,self.o=make()
        self.losses=run(self.m,self.o,[],2,self.root)
    def tearDown(self): self.tmp.cleanup()
    def test_exact(self):
        expected=run(self.m,self.o,self.losses,6)
        a=snapshot(self.m,self.o,expected)
        m,o=make();torch.rand(16);random.random()
        losses=restore(self.root,IDENTITY,m,o,TOTAL)
        self.assertEqual(len(losses),2)
        b=snapshot(m,o,run(m,o,losses,6))
        self.assertTrue(equal(a,b))
    def test_stage_ignored(self):
        (self.root/".pending-broken").mkdir()
        self.assertEqual(len(restore(self.root,IDENTITY,*make(),TOTAL)),2)
    def test_identity(self):
        with self.assertRaises(ValueError):restore(self.root,dict(IDENTITY,order="other"),*make(),TOTAL)
    def test_corrupt_no_fallback(self):
        with (self.root/"step-00000002"/"state.pt").open("ab") as f:f.write(b"x")
        with self.assertRaises(ValueError):restore(self.root,IDENTITY,*make(),TOTAL)
    def test_missing_no_fallback(self):
        (self.root/"step-00000003").mkdir()
        with self.assertRaises(ValueError):restore(self.root,IDENTITY,*make(),TOTAL)
    def test_duplicate(self):
        with self.assertRaises(FileExistsError):save(self.root,IDENTITY,self.m,self.o,self.losses,TOTAL)
    def test_optimizer_order(self):
        m,o=make();o=torch.optim.AdamW(list(reversed(list(m.parameters()))),lr=.005)
        with self.assertRaises(ValueError):restore(self.root,IDENTITY,m,o,TOTAL)
    def test_total(self):
        with self.assertRaises(ValueError):restore(self.root,IDENTITY,*make(),TOTAL+1)

def priority():
    # Standalone tests may run anywhere; on the actual lab use existing marker.
    root=os.environ.get("ORACLE_LAB_ROOT")
    if root:
        p=Path(root)
        paths=[p,p/"olie53",p/"olie-technical-v21",p/"olie-specialist-c68k-arm64-v1",p/"oracle-fusion/evolution-lab",p/"oracle-fusion/fusion20-lineage"]
        if any((x/"PAUSE").exists() for x in paths):raise RuntimeError("pause")
        sys.path.insert(0,str(p/"xld")) if str(p/"xld") not in sys.path else None
        from oracle_priority import training_blocked
        if training_blocked(p):raise RuntimeError("interactive priority")

def bench(mode,root):
    priority()
    root=Path(root);root.mkdir(exist_ok=True)
    m,o=make();start=time.perf_counter()
    if mode=="baseline":
        losses=run(m,o,[],TOTAL,gate=priority)
    elif mode=="save":
        losses=run(m,o,[],TOTAL,root/"checkpoints",gate=priority)
    elif mode=="interrupt":
        losses=run(m,o,[],24,root/"checkpoints",gate=priority)
    elif mode=="resume":
        torch.rand(12);random.random()
        losses=restore(root/"checkpoints",IDENTITY,m,o,TOTAL)
        if len(losses)!=24:raise ValueError("expected cursor 24")
        losses=run(m,o,losses,TOTAL,root/"checkpoints",gate=priority)
    else: raise ValueError(mode)
    elapsed=time.perf_counter()-start
    torch.save(snapshot(m,o,losses),root/(mode+".pt"))
    result={"mode":mode,"seconds":elapsed,"steps":len(losses),
            "checkpoint_bytes":sum(p.stat().st_size for p in (root/"checkpoints").rglob("*") if p.is_file())}
    (root/(mode+".json")).write_text(json.dumps(result))
    print(json.dumps(result))

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="bench":bench(sys.argv[2],sys.argv[3])
    elif len(sys.argv)>1 and sys.argv[1]=="compare":
        root=Path(sys.argv[2])
        load=lambda p:torch.load(p,map_location="cpu",weights_only=True)
        a=load(root/"baseline/baseline.pt")
        b=load(root/"saved/save.pt")
        c=load(root/"resumed/resume.pt")
        result={"uninterrupted_checkpoint_exact":equal(a,b),"cross_process_resume_exact":equal(a,c)}
        print(json.dumps(result))
        if not all(result.values()):sys.exit(1)
    else:unittest.main()
