import unittest
from lineage import sha
from multigeneration import diagnose_chain, verified_exclusions
from diagnostic_exposure import diagnose_exposure
from history_overlap import audit_history
import test_multigeneration

class DiagnosticTests(unittest.TestCase):
    setUp = test_multigeneration.ChainTests.setUp
    tearDown = test_multigeneration.ChainTests.tearDown
    write = test_multigeneration.ChainTests.write
    relink = test_multigeneration.ChainTests.relink
    full = test_multigeneration.ChainTests.full
    batch = staticmethod(test_multigeneration.ChainTests.batch)

    def wrong_anchor(self):
        self.previous["candidate"] = self.c.name
        # Modern roots must record explicit fresh artifacts.
        from lineage import artifact_hashes
        self.reports[0]["lineage"] = dict(schema=1, mode="fresh",
            parent=None, artifacts=artifact_hashes(self.p))
        self.relink()

    def diagnostic(self, **kw):
        return diagnose_chain(self.r, self.paths[-1].name,
            sha(self.paths[-1]/"report.json"), "r", self.previous, **kw)

    @staticmethod
    def projected_batch(report):
        # Last child validation intentionally contains reversed carry pair.
        shard=report["continuous_shard"]
        rows={s:[{"key":("other",s,shard,i)} for i in range(n)]
              for s,n in (("train",80),("validation",10),("test",10))}
        if shard==0: rows["train"][0]={"key":("m68k","add.b-c",3,253)}
        if shard==4: rows["validation"][0]={"key":("m68k","add.b-c",253,3)}
        return rows

    def exposure(self, regen=None):
        return diagnose_exposure(self.r, self.paths[-1].name,
            sha(self.paths[-1]/"report.json"),"r",self.previous,
            regen or self.projected_batch,lambda row:row["key"])

    def test_strict_refusal_but_diagnostic_complete(self):
        self.wrong_anchor()
        with self.assertRaisesRegex(ValueError,"evaluation fingerprint"):
            self.full()
        d=self.diagnostic()
        self.assertEqual(len(d["chain"]),5)
        self.assertFalse(d["independent_root_matched"])
        self.assertEqual(d["status"],"structural_lineage_diagnostic")
        self.assertFalse(d["evaluation_admitted"])

    def test_diagnostic_cannot_enter_evaluation_apis(self):
        self.wrong_anchor()
        d=self.diagnostic()
        with self.assertRaisesRegex(ValueError,"unverified lineage"):
            verified_exclusions(self.r,d,self.batch,lambda r:r["key"])
        with self.assertRaisesRegex(ValueError,"unverified lineage"):
            audit_history(self.r,d,self.batch,lambda r:r["key"])

    def test_valid_anchor_still_strict_and_diagnostic_nonadmitting(self):
        self.assertEqual(self.full()["status"],"known_lineage_complete")
        d=self.diagnostic()
        self.assertTrue(d["independent_root_matched"])
        self.assertFalse(d["evaluation_admitted"])

    def test_legacy_unanchored_rejected(self):
        self.previous["candidate"]=self.c.name
        with self.assertRaisesRegex(ValueError,"unanchored legacy root"):
            self.diagnostic()

    def test_artifact_tamper_remains_rejected(self):
        self.wrong_anchor()
        (self.paths[2]/"adapter"/"adapter_model.safetensors").write_text("tampered")
        with self.assertRaisesRegex(ValueError,"parent artifact"):
            self.diagnostic()

    def test_report_tamper_remains_rejected(self):
        self.wrong_anchor()
        self.reports[2]["model"]="other"
        self.write(self.paths[2],self.reports[2])
        with self.assertRaisesRegex(ValueError,"report fingerprint"):
            self.diagnostic()

    def test_limited_depth_rejected(self):
        self.wrong_anchor()
        with self.assertRaisesRegex(ValueError,"depth limit"):
            self.diagnostic(limit=4)

    def test_exposure_counts_and_no_admission(self):
        self.wrong_anchor()
        d=self.exposure()
        self.assertEqual(d["split_presentations"],{"train":400,"validation":50,"test":50})
        self.assertEqual(d["current"]["validation"]["ordered_hits"],0)
        self.assertEqual(d["current"]["validation"]["commutative_hits"],1)
        self.assertFalse(d["evaluation_admitted"])
        self.assertNotIn("chain",d)

    def test_missing_split_refuses(self):
        self.wrong_anchor()
        with self.assertRaisesRegex(ValueError,"split size"):
            self.exposure(lambda r:{"train":[]})

    def test_unknown_projection_refuses(self):
        self.wrong_anchor()
        def bad(r):
            rows=self.projected_batch(r)
            rows["train"][0]["key"]=None
            return rows
        with self.assertRaisesRegex(ValueError,"unknown"):
            self.exposure(bad)

if __name__=="__main__":
    unittest.main()
