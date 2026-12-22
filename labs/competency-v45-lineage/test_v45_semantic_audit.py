import json
import tempfile
import unittest
from pathlib import Path
from v45_semantic_audit import OPS, audit, digest, keys, overlap, sha

def row(op,x=0,y=0,options=None,answer=None,cpu=68000):
    prefix=f"NEO{cpu} {op} (D0=w0, D1=w1). Ignore flags. w0={x}, w1={y}. "
    if options:
        prompt=prefix+"Which equivalent ARM64 instruction for all inputs? "+" ".join(f"{i+1}) {o}" for i,o in enumerate(options))+" Return option number."
        return dict(prompt=prompt,domain="arm64",family="translate",answer=str(answer if answer is not None else options.index(OPS[op])+1))
    return dict(prompt=prefix+f"After {OPS[op]} unsigned w0?",domain="arm64",family="execute",answer=str(answer))


class Keys(unittest.TestCase):
    def setUp(self):
        self.op="ADD.L D1,D0"; self.menu=list(OPS.values())[:4]
    def test_menu_permutation(self):
        a=row(self.op,12,34,self.menu)
        b=row(self.op,56,78,self.menu[::-1],cpu=68060)
        self.assertNotEqual(keys(a)[1],keys(b)[1])
        self.assertEqual(keys(a)[2],keys(b)[2])
        result=overlap([a],[b],lambda _:None)["families"]["translate"]
        self.assertEqual((result["exact"],result["ordered"],result["coarse"],result["new_recognized"]),(0,0,1,1))
    def test_bad_menu(self):
        for opts,ans in (([self.menu[0]]*4,1),(self.menu,2),(list(OPS.values())[1:5],1)):
            with self.assertRaises(ValueError):keys(row(self.op,options=opts,answer=ans))
    def test_unknown_cpu(self):
        with self.assertRaises(ValueError):keys(row(self.op,answer=0,cpu=68050))
    def test_register_range(self):
        with self.assertRaises(ValueError):keys(row(self.op,2**32,0,answer=0))
    def test_mismatch(self):
        r=row(self.op,1,2,answer=3);r["family"]="translate"
        with self.assertRaises(ValueError):keys(r)
    def test_bad_label(self):
        with self.assertRaises(ValueError):keys(row(self.op,1,2,answer=4))
    def test_partial_move(self):
        a=row("MOVE.B D1,D0",0x12345600,0xdeadbeef,answer=0x123456ef)
        b=row("MOVE.B D1,D0",0x123456ff,0xef,answer=0x123456ef)
        self.assertEqual(keys(a),keys(b))
        c=row("MOVE.W D1,D0",0x123456ff,0xef,answer=0x123400ef)
        self.assertNotEqual(keys(a),keys(c))
    def test_arithmetic(self):
        a=row(self.op,0xffffffff,2,answer=1);b=row(self.op,2,0xffffffff,answer=1)
        self.assertEqual(keys(a),keys(b))
        a=row("SUB.L D1,D0",0,1,answer=0xffffffff);b=row("SUB.L D1,D0",1,0,answer=1)
        self.assertNotEqual(keys(a),keys(b))
    def test_unary(self):
        for op,x,y,answer in [("EXT.L D0",0x12348000,0,0xffff8000),("SWAP D0",0x1234abcd,0,0xabcd1234),("NOT.L D0",0xfffffffe,0,1)]:
            self.assertEqual(keys(row(op,x,y,answer=answer)),keys(row(op,x,y+1,answer=answer)))


def generator(g,k,d):
    b={s:[] for s in ("train","validation","test")}
    for j in range(100):
        s="train" if j<80 else "validation" if j<90 else "test"
        r=row("ADD.L D1,D0",k*100+j,2,answer=k*100+j+2)
        b[s].append(dict(r,id=f"{k}-{j}",split=s))
    return "bank",b


class Chain(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
    def create(self,k,prior,parent=None):
        name=f"continuous-{k:06d}";p=self.root/name;p.mkdir();a=p/"adapter";a.mkdir()
        for f in ("adapter_config.json","adapter_model.safetensors"):
            (a/f).write_text(f+"synthetic"+str(k))
        arts={q.name:sha(q) for q in a.iterdir()};_,b=generator(1000000,k,"arm64")
        data=dict(model="synthetic",revision="revision",evaluation_scope="v45_translate",domain="arm64",
                  accepted_experimental=True,promoted=False,adapter_saved=True,practice_replay_ids=[],
                  curriculum_generation=1000000,continuous_shard=k,bank_sha256="bank",batch_sha256=digest(b),
                  batch_split_sha256={s:digest(sorted(r["id"] for r in b[s])) for s in b},
                  train=80,train_shards=[k],train_presentations=80,epochs=1,prior_experimental=prior)
        if parent:
            data["lineage"]=dict(schema=1,mode="inherited",parent=parent,artifacts=arts)
        elif not prior:
            data["lineage"]=dict(schema=1,mode="fresh",artifacts=arts)
        (p/"report.json").write_text(json.dumps(data))
        return dict(run=name,report_sha256=sha(p/"report.json"),artifacts=arts)
    def run_audit(self,m):
        return audit(self.root,m["run"],m["report_sha256"],"revision",generator,lambda _:None)
    def test_complete(self):
        p=self.create(1,False);c=self.create(2,True,p)
        result=self.run_audit(c);self.assertEqual(result["status"],"known_lineage_complete");self.assertEqual(result["known_training_rows"],160)
    def test_missing_ancestor(self):
        p=self.create(1,True);c=self.create(2,True,p)
        result=self.run_audit(c);self.assertEqual(result["status"],"blocked_missing_ancestor_provenance")
        self.assertEqual(len(result["chain"]),2);self.assertFalse(result["model_evaluation"])
    def test_parent_tamper(self):
        p=self.create(1,False);c=self.create(2,True,p)
        (self.root/p["run"]/"adapter"/"adapter_config.json").write_text("tampered")
        with self.assertRaises(ValueError):self.run_audit(c)
    def test_report_tamper(self):
        p=self.create(1,False);c=self.create(2,True,p)
        (self.root/p["run"]/"report.json").write_text("{}")
        with self.assertRaises(ValueError):self.run_audit(c)
    def test_bad_batch(self):
        c=self.create(2,False);p=self.root/c["run"]/"report.json";r=json.loads(p.read_bytes());r["batch_sha256"]="bad"
        p.write_text(json.dumps(r));c["report_sha256"]=sha(p)
        with self.assertRaises(ValueError):self.run_audit(c)
    def test_cycle(self):
        p=self.create(1,False);c=self.create(2,True,p)
        path=self.root/c["run"]/"report.json";r=json.loads(path.read_bytes());r["lineage"]["parent"]=c
        path.write_text(json.dumps(r));c["report_sha256"]=sha(path)
        with self.assertRaises(ValueError):self.run_audit(c)

if __name__=="__main__":unittest.main()
