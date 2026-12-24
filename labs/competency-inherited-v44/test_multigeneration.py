import unittest

from lineage import artifact_hashes, sha, verify
from multigeneration import verify_chain, verified_exclusions, summarize_exclusions
import test_lineage


class ChainTests(unittest.TestCase):
    write = test_lineage.LineageTests.write
    tearDown = test_lineage.LineageTests.tearDown
    check = test_lineage.LineageTests.check

    def setUp(self):
        test_lineage.LineageTests.setUp(self)
        self.paths = [self.p, self.c]
        self.reports = [self.parent, self.child]
        for n in range(3, 6):
            path = self.r / f"continuous-{n:06}"
            (path / "adapter").mkdir(parents=True)
            for f in ("adapter_config.json", "adapter_model.safetensors"):
                (path / "adapter" / f).write_text(path.name + f)
            row = dict(self.base, prior_experimental=True, continuous_shard=n-1)
            self.paths.append(path)
            self.reports.append(row)
        self.relink()

    def relink(self):
        self.write(self.paths[0], self.reports[0])
        for i in range(1, len(self.paths)):
            p, c = self.paths[i-1:i+1]
            self.reports[i]["lineage"] = dict(schema=1, mode="inherited",
                parent=dict(run=p.name, report_sha256=sha(p/"report.json"),
                            artifacts=artifact_hashes(p)),
                artifacts=artifact_hashes(c))
            self.write(c, self.reports[i])

    def full(self, **kw):
        return verify_chain(self.r, self.paths[-1].name,
            sha(self.paths[-1]/"report.json"), "r", self.previous, **kw)

    def test_baseline_rejects_deep(self):
        with self.assertRaisesRegex(ValueError, "additional ancestor unsupported"):
            verify(self.r, self.paths[-1].name, sha(self.paths[-1]/"report.json"),
                   "r", self.previous)

    def test_complete_five(self):
        result = self.full()
        self.assertEqual([x["run"] for x in result["chain"]],
                         [p.name for p in reversed(self.paths)])
        self.assertEqual(result["root"], self.p.name)

    def test_two_parent_compatible(self):
        result = verify_chain(self.r, self.c.name, sha(self.c/"report.json"), "r", self.previous)
        self.assertEqual(result["root"], self.check()["parent"])

    def test_deep_report_tamper(self):
        self.reports[2]["model"] = "other"
        self.write(self.paths[2], self.reports[2])
        with self.assertRaisesRegex(ValueError, "report fingerprint"): self.full()

    def test_deep_artifact_tamper(self):
        (self.paths[2]/"adapter"/"adapter_model.safetensors").write_text("tampered")
        with self.assertRaisesRegex(ValueError, "parent artifact"): self.full()

    def test_deep_shard_reused(self):
        self.reports[3]["continuous_shard"] = 0
        self.relink()
        with self.assertRaisesRegex(ValueError, "reused training shard"): self.full()

    def test_deep_scope_mismatch(self):
        self.reports[2]["curriculum_generation"] = 2
        self.relink()
        with self.assertRaisesRegex(ValueError, "curriculum mismatch"): self.full()

    def test_depth_limit(self):
        with self.assertRaisesRegex(ValueError, "depth limit"): self.full(limit=4)

    def test_wrong_root_audit(self):
        self.previous["candidate"] = self.c.name
        with self.assertRaisesRegex(ValueError, "evaluation fingerprint"): self.full()

    def test_missing_ancestor_provenance(self):
        self.reports[2]["lineage"] = None
        self.write(self.paths[2], self.reports[2])
        # Re-pin its descendants without repairing the missing record.
        for i in (3, 4):
            self.reports[i]["lineage"]["parent"]["report_sha256"] = sha(self.paths[i-1]/"report.json")
            self.write(self.paths[i], self.reports[i])
        with self.assertRaisesRegex(ValueError, "inconsistent inherited"): self.full()

    @staticmethod
    def batch(report):
        return {s: [{"key": (report["continuous_shard"], s, i)} for i in range(n)]
                for s, n in (("train",80), ("validation",10), ("test",10))}

    def test_all_ancestor_splits_excluded(self):
        rows, keys = verified_exclusions(self.r, self.full(), self.batch, lambda r:r["key"])
        self.assertEqual((len(rows), len(keys)), (500,500))
        self.assertIn((0,"train",0), keys)
        self.assertIn((2,"test",9), keys)
        self.assertIn((4,"validation",0), keys)
        self.assertFalse(summarize_exclusions(rows,keys)["evaluation_admitted"])

    def test_unknown_operand(self):
        with self.assertRaisesRegex(ValueError, "unrecognized"):
            verified_exclusions(self.r, self.full(), self.batch, lambda r:None)

    def test_incomplete_batch(self):
        with self.assertRaisesRegex(ValueError, "split size"):
            verified_exclusions(self.r, self.full(), lambda r:{"train":[]}, lambda r:r)

    def test_changed_after_verify(self):
        lin = self.full()
        self.reports[2]["model"] = "changed"
        self.write(self.paths[2], self.reports[2])
        with self.assertRaisesRegex(ValueError, "report fingerprint"):
            verified_exclusions(self.r, lin, self.batch, lambda r:r["key"])


if __name__ == "__main__":
    unittest.main()
