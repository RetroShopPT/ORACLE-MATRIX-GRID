import unittest
import test_multigeneration
from history_overlap import audit_history

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_multigeneration.ChainTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.chain = self.fixture.full()
        self.batch = {
            i: {split: [dict(prompt=f"{i}:{split}:{j}", key=(i,split,j))
                        for j in range(n)]
                for split,n in (("train",80),("validation",10),("test",10))}
            for i in range(5)
        }

    def check(self):
        return audit_history(self.fixture.r, self.chain,
            lambda r: self.batch[r["continuous_shard"]], lambda r:r["key"])

    def test_clean(self):
        report = self.check()
        self.assertEqual(report["train_presentations"],400)
        self.assertEqual(report["unique_train_projected"],400)
        self.assertEqual(report["current"]["test"]["cumulative_train"]["projected_hits"],0)
        self.assertFalse(report["evaluation_admitted"])

    def test_inherited_exposure_not_visible_in_same_shard(self):
        self.batch[4]["test"][0]["key"] = self.batch[0]["train"][0]["key"]
        m=self.check()["current"]["test"]
        self.assertEqual(m["baseline_current_train"]["projected_hits"],0)
        self.assertEqual(m["cumulative_train"]["projected_hits"],1)
        self.assertEqual(m["cumulative_train"]["exact_hits"],0)

    def test_exact_and_projected_deduplicate_exposure(self):
        src=self.batch[0]["train"][1].copy()
        self.batch[3]["train"][0]=src.copy()
        self.batch[4]["validation"][0]=src.copy()
        m=self.check()["current"]["validation"]
        self.assertEqual(m["cumulative_train"]["exact_hits"],1)
        self.assertEqual(m["cumulative_train"]["projected_hits"],1)

    def test_prior_evaluation_later_training(self):
        self.batch[4]["train"][0]=self.batch[0]["test"][0].copy()
        r=self.check()
        self.assertEqual(r["per_generation"][0]["metrics"]["test"]["cumulative_train"]["exact_hits"],0)
        self.assertEqual(r["current"]["test"]["prior_evaluation_to_current_train"]["exact_hits"],1)

    def test_distinct_prior_validation_and_test(self):
        self.batch[4]["train"][0]=self.batch[1]["validation"][0].copy()
        m=self.check()["current"]
        self.assertEqual(m["validation"]["prior_evaluation_to_current_train"]["exact_hits"],1)
        self.assertEqual(m["test"]["prior_evaluation_to_current_train"]["exact_hits"],0)

    def test_prior_validation_selection_overlap(self):
        self.batch[4]["test"][0]["key"]=self.batch[0]["validation"][0]["key"]
        self.batch[4]["test"][1]["key"]=self.batch[4]["validation"][1]["key"]
        m=self.check()["current"]["test"]
        self.assertEqual(m["cumulative_train"]["projected_hits"],0)
        self.assertEqual(m["prior_validation"]["projected_hits"],1)
        self.assertEqual(m["cumulative_validation"]["projected_hits"],2)

    def test_prior_test_not_new_independent_case(self):
        self.batch[4]["test"][0]=self.batch[1]["test"][0].copy()
        m=self.check()["current"]["test"]
        self.assertEqual(m["prior_test"]["exact_hits"],1)
        self.assertEqual(m["cumulative_train"]["exact_hits"],0)

    def test_unrecognized_fails(self):
        self.batch[0]["train"][0]["key"]=None
        with self.assertRaisesRegex(ValueError,"projection"):self.check()

    def test_split_size_fails(self):
        self.batch[0]["test"].pop()
        with self.assertRaisesRegex(ValueError,"split size"):self.check()

    def test_changed_report_fails(self):
        self.fixture.paths[0].joinpath("report.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"fingerprint"):self.check()

    def test_no_payload_in_output(self):
        import json
        self.assertNotIn("0:train:0",json.dumps(self.check()))

if __name__=="__main__":
    unittest.main()
