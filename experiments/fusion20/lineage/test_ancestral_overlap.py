import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from adapter_lineage import lineage_record,parent_record
from ancestral_overlap import audit_one,count,projection,walk
from operand_overlap import digest

CHOICES=["add w0,w0,w1","sub w0,w0,w1","orr w0,w0,w1","mvn w0,w0"]
def choice(x,y,options=None,cpu=68000,op="ADD.L D1,D0"):
    menu=" ".join(f"{i+1}) {v}" for i,v in enumerate(options or CHOICES))
    return f"NEO{cpu} {op} (D0=w0, D1=w1). Ignore flags. w0={x}, w1={y}. Which equivalent ARM64 instruction for all inputs? {menu} Return option number."
def execute(x,y,op="MOVE.B D1,D0",asm="bfi w0,w1,#0,#8"):
    return f"NEO68000 {op} (D0=w0, D1=w1). Ignore flags. w0={x}, w1={y}. After {asm} unsigned w0?"
def row(id,prompt,answer="0"):
    return dict(id=id,prompt=prompt,answer=answer)

class ProjectionTest(unittest.TestCase):
    def test_choice_order_and_irrelevant_operands(self):
        a,b=row("a",choice(1,2), "1"),row("b",choice(99,23,CHOICES[::-1]),"4")
        m=count([a],[b])
        self.assertEqual((m["exact_hits"],m["projected_hits"],m["union_hits"]),(0,1,1))
        self.assertEqual(m["projected_label_conflicts"],0)
        self.assertEqual(m["projected_label_unknown"],0)
    def test_conflicting_projection_labels_reported(self):
        a=row("a",choice(1,2),"1")
        b=row("b",choice(99,23,CHOICES[::-1]),"1")
        self.assertEqual(count([a],[b])["projected_label_conflicts"],1)
    def test_choice_cpu_and_menu_preserved(self):
        a=row("a",choice(1,2))
        for prompt in [choice(1,2,cpu=68010),choice(1,2,["add w0,w0,w1","sub w0,w0,w1","orr w0,w0,w1","eor w0,w0,w1"]),choice(1,2,op="SUB.L D1,D0")]:
            self.assertNotEqual(projection(a),projection(row("b",prompt)))
    def test_execute_projection(self):
        a,b=row("a",execute(0x12340001,0x5007)),row("b",execute(0x123400ff,0x9007))
        self.assertEqual(projection(a),projection(b))
        self.assertNotEqual(projection(a),projection(row("c",execute(0x12340101,0x5007))))
    def test_execute_not_choice(self):
        self.assertNotEqual(projection(row("a",execute(1,2))),projection(row("b",choice(1,2))))
    def test_reject_bad_choice(self):
        self.assertIsNone(projection(row("a",choice(1,2,CHOICES[:3]+[CHOICES[0]]))))
        self.assertIsNone(projection(row("a",choice(1,2).replace("1)","9)"))))
    def test_v42_masks_and_task_domain(self):
        a=row("a","C: Rotate low 16 bits of 65538 left 4 within 16 bits.")
        b=row("b","C: Rotate low 16 bits of 131074 left 4 within 16 bits.")
        self.assertEqual(projection(a),projection(b))
        self.assertNotEqual(projection(a),projection(row("c",b["prompt"].replace("C:","ARM64:"))))
        self.assertNotEqual(projection(a),projection(row("d",b["prompt"].replace("left 4","left 3"))))
    def test_same_answer_not_equivalence(self):
        a=row("a","unrecognized A","1")
        b=row("b","unrecognized B","1")
        m=count([a],[b])
        self.assertEqual((m["exact_hits"],m["projected_hits"],m["target_recognized"]),(0,0,0))
    def test_exact_unknown_still_counts(self):
        a=row("a","unrecognized A")
        m=count([a],[a])
        self.assertEqual((m["exact_hits"],m["projected_hits"],m["union_hits"]),(1,0,1))
    def test_m68k_legacy_projector(self):
        a=row("a","MC68000: EXT.W D0 with D0=256. Low word unsigned?")
        b=row("b","MC68000: EXT.W D0 with D0=512. Low word unsigned?")
        self.assertIsNotNone(projection(a))
        self.assertEqual(projection(a),projection(b))

class AncestryTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.runs=Path(self.temp.name)
        self.batches={}
    def tearDown(self):
        self.temp.cleanup()
    def make(self,i,train,validation,test,parent=None,accepted=False,legacy=False):
        b=dict(train=train,validation=validation,test=test)
        self.batches[i]=b
        folder=self.runs/f"continuous-{i:06d}"
        folder.mkdir()
        adapter=None
        if accepted:
            adapter=folder/"adapter";adapter.mkdir()
            (adapter/"adapter_model.safetensors").write_bytes(b"fixture")
            (adapter/"adapter_config.json").write_text("{}")
        r=dict(domain="arm64",revision="fixture",curriculum_generation=1000000,continuous_shard=i,
               bank_sha256="fixture",batch_sha256=digest(b),batch_split_sha256={
                 s:hashlib.sha256(json.dumps(sorted(x["id"] for x in rows),separators=(",",":")).encode()).hexdigest() for s,rows in b.items()},
               evaluation_scope="v45_translate",accepted_experimental=accepted,prior_experimental=parent is not None,practice_replay_ids=[])
        if not legacy:
            r["lineage"]=lineage_record(parent_record(parent) if parent else None,adapter)
        p=folder/"report.json"
        p.write_text(json.dumps(r))
        return p
    def generator(self,g,k,d):
        return "fixture",self.batches[k]
    def fixtures(self,legacy=False):
        # No exact shared prompt and no current-train overlap, but the
        # inherited parent's train and held-out selection tasks do overlap.
        p=self.make(1,[row("a",choice(1,2))],[row("b",choice(1,2,cpu=68010))],[],accepted=True,legacy=legacy)
        c=self.make(2,[row("c",choice(2,3,cpu=68020))],[row("d",choice(8,9,CHOICES[::-1]))],[row("e",choice(44,55,cpu=68010))],parent=p)
        return p,c
    def test_known_parent_and_projection(self):
        p,c=self.fixtures()
        result,_,_=audit_one(self.runs,c,self.generator)
        self.assertEqual(result["chain_status"],"explicit_fresh_root")
        self.assertEqual(result["evaluation_status"],"observed_overlap")
        self.assertEqual(result["metrics"]["validation"]["current"]["union_hits"],0)
        self.assertEqual(result["metrics"]["validation"]["ancestor_train"]["projected_hits"],1)
        self.assertEqual(result["metrics"]["test"]["ancestor_eval"]["projected_hits"],1)
    def test_legacy_stops_without_inference(self):
        p,c=self.fixtures(legacy=True)
        parents,status=walk(self.runs,c)
        self.assertEqual(status,"legacy_unknown")
        self.assertEqual(len(parents),1)
    def test_tampered_parent_not_counted(self):
        p,c=self.fixtures()
        p.write_text(p.read_text()+" ")
        parents,status=walk(self.runs,c)
        self.assertEqual((parents,status),([],"invalid"))
    def test_batch_fingerprint_mismatch(self):
        p,c=self.fixtures()
        self.batches[1]["train"][0]["answer"]="changed"
        with self.assertRaises(ValueError):
            audit_one(self.runs,c,self.generator)
    def test_unknown_zero_is_not_independent(self):
        p=self.make(1,[row("a","unrecognized")],[],[],legacy=True,accepted=True)
        c=self.make(2,[row("b","other")],[row("c","third")],[row("d","fourth")],parent=p)
        result,_,_=audit_one(self.runs,c,self.generator)
        self.assertEqual(result["evaluation_status"],"unknown")

if __name__=="__main__":
    unittest.main()
