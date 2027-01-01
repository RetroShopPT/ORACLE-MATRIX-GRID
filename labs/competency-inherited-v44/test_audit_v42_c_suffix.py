import hashlib
import json
import random
import tempfile
import unittest
from pathlib import Path

from audit_v42_c_suffix import audit, digest, native_key, overlap
from lineage import artifact_hashes, sha
from multigeneration import verify_chain


def native(x, n):
    return f"C: uint32_t x={x}u; x ^= x >> {n}; return x & 255u;"


class SuffixTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.runs = root/"runs"
        self.runs.mkdir()
        self.bank = root/"bank.jsonl"
        self.rows = []
        self.names = [f"continuous-{i:06d}" for i in range(1,4)]
        self.rev = "ref"
        for shard in range(3):
            for j in range(100):
                self.rows.append(dict(id=f"row-{shard}-{j}",domain="c",
                    split="train" if j<80 else "validation" if j<90 else "test",
                    prompt=f"C: synthetic {shard} {j}",answer="0"))
        # Same relevant bits, different high bits, same shift, different text.
        self.rows[0]["prompt"] = native(3, 5)
        self.rows[280]["prompt"] = native(3+(1<<20), 5)
        self.rows[291]["prompt"] = self.rows[1]["prompt"]
        self.rebuild()

    def rebuild(self, mutation=None):
        self.bank.write_bytes(b"".join(json.dumps(r).encode()+b"\n" for r in self.rows))
        parent = None
        for shard, name in enumerate(self.names):
            p = self.runs/name
            p.mkdir(exist_ok=True)
            a = p/"adapter"
            a.mkdir(exist_ok=True)
            (a/"adapter_config.json").write_text("{}")
            (a/"adapter_model.safetensors").write_bytes(str(shard).encode())
            batch = {s:[r for r in self.rows[shard*100:(shard+1)*100] if r["split"]==s]
                     for s in ("train","validation","test")}
            report = dict(evaluation_scope="v42_project_traces",domain="c",revision=self.rev,
                accepted_experimental=True,adapter_saved=True,promoted=False,practice_replay_ids=[],
                model="fixture",curriculum_generation=1,bank_sha256=sha(self.bank),
                continuous_shard=shard,batch_sha256=digest(batch),
                batch_split_sha256={s:digest(sorted(r["id"] for r in sub)) for s,sub in batch.items()},
                prior_experimental=True,
                lineage=None if parent is None else dict(schema=1,mode="inherited",parent=parent,artifacts=artifact_hashes(p)))
            if mutation:
                mutation(shard, report)
            f=p/"report.json"
            f.write_text(json.dumps(report))
            parent=dict(run=name,report_sha256=sha(f),artifacts=artifact_hashes(p))
        self.pin=parent["report_sha256"]

    def audit(self, **kw):
        return audit(self.runs,self.bank,self.names[-1],self.pin,self.rev,**kw)

    def test_baseline_rejects_c_candidate_no_diagnostic(self):
        with self.assertRaisesRegex(ValueError,"unsupported experiment provenance"):
            verify_chain(self.runs,self.names[-1],self.pin,self.rev,{},evaluation_scope="v42_project_traces")

    def test_legacy_boundary_and_cross_ancestor_overlap(self):
        a=self.audit()
        self.assertEqual((a["status"],a["known_reports"],a["verified_parent_links"],a["known_rows"],a["known_train"]),("legacy_unknown",3,2,300,240))
        self.assertFalse(a["evaluation_admitted"])
        self.assertFalse(a["anchored_independent_evaluation"])
        self.assertEqual(a["metrics"]["known_prior_train_to_validation"]["native_projected_hits"],1)
        self.assertEqual(a["metrics"]["known_prior_train_to_validation"]["exact_hits"],0)
        self.assertEqual(a["metrics"]["known_prior_train_to_test"]["exact_hits"],1)

    def test_explicit_fresh_root_still_unanchored(self):
        def change(i,r):
            if i==0:
                r["prior_experimental"]=False
                r["lineage"]=dict(schema=1,mode="fresh",parent=None,artifacts=artifact_hashes(self.runs/self.names[i]))
        self.rebuild(change)
        a=self.audit()
        self.assertEqual(a["status"],"explicit_fresh_unanchored")
        self.assertFalse(a["evaluation_admitted"])

    def test_parent_tamper(self):
        (self.runs/self.names[0]/"adapter"/"adapter_model.safetensors").write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError,"parent artifact mismatch"):self.audit()

    def test_report_tamper(self):
        f=self.runs/self.names[1]/"report.json"
        f.write_bytes(f.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"report fingerprint mismatch"):self.audit()

    def test_bank_tamper(self):
        self.bank.write_bytes(self.bank.read_bytes().replace(b"synthetic 0 1",b"synthetic 0 9",1))
        with self.assertRaisesRegex(ValueError,"unverified bank"):self.audit()

    def test_invalid_reports_fail_closed(self):
        cases=[
            ("promoted",True),("adapter_saved",False),("accepted_experimental",False),
            ("practice_replay_ids",["unexpected"]),("domain","m68k"),("revision","other"),
            ("evaluation_scope","v44_m68k"),("bank_sha256","0"*64),
            ("batch_sha256","0"*64),("batch_split_sha256",{}),
            ("curriculum_generation",2),("model","other"),("continuous_shard",True),
            ("prior_experimental",False),("lineage",{"schema":True})]
        for k,v in cases:
            with self.subTest(k=k):
                self.rebuild(lambda i,r:r.update({k:v}) if i==1 else None)
                with self.assertRaises(ValueError):self.audit()

    def test_duplicate_identity(self):
        self.rows[201]["id"]=self.rows[1]["id"]
        self.rebuild()
        with self.assertRaisesRegex(ValueError,"reused row identity"):self.audit()

    def test_depth_limit(self):
        with self.assertRaisesRegex(ValueError,"depth limit"):self.audit(limit=2)

    def test_projection_independent_bit_arithmetic(self):
        rng=random.Random(107) # public synthetic test, not the frozen holdout
        for n in range(1,13):
            for _ in range(200):
                x=rng.getrandbits(32)
                relevant=255|(255<<n)
                y=x^(rng.getrandbits(32)&~relevant)
                self.assertEqual(native_key(native(x,n)),native_key(native(y,n)))
                oracle=lambda v:sum((((v//2**i)%2+(v//2**(i+n))%2)%2)*2**i for i in range(8))
                self.assertEqual(oracle(x),oracle(y))
                self.assertNotEqual(native_key(native(x,n)),native_key(native(x^1,n)))
        for p in (native(2**32,1),native(1,0),native(1,13),"unrecognized"):
            self.assertIsNone(native_key(p))

    def test_unknown_family_not_claimed(self):
        r=[{"prompt":"unrecognized"}]
        a=overlap(r,r)
        self.assertEqual((a["exact_hits"],a["native_source_recognized"],a["native_projected_hits"]),(1,0,0))


if __name__=="__main__":unittest.main()
