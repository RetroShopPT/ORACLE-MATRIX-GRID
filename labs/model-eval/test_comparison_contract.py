"""Synthetic fixtures only: validate comparability, not model quality."""
import copy
import unittest

from compare_reports import compare, compare_legacy, SCOPE
from model_probe import cases, fingerprint

TEST_SEED=1
TEST_PIN=fingerprint(cases(TEST_SEED))

def pinned_compare(before,after):
    return compare(before,after,expected_suite_sha256=TEST_PIN)


def fixture():
    rows=[dict(id=row["id"],domain=row["domain"],correct=i==0,completed=True,
               total_ms=2 if i==0 else 8,ttft_ms=1 if i==0 else 3)
          for i,row in enumerate(cases(TEST_SEED))]
    before=dict(suite_sha256=TEST_PIN, node="fixture-node", backend="ollama",
                threads=2, context=1024, device="fixture", model="base",
                seed=1, scope=SCOPE, sessions=1, timing_comparable=True,
                total=24,correct=1,complete=24,rows=rows,
                comparison_identity=dict(node="fixture-node",engine_revision="engine-v1",
                    model_revision="b"*64,device="fixture",execution_config="fixed-fixture"),
                comparison_settings=dict(backend="ollama",route="http://127.0.0.1:12345/api/chat",
                    seed=1,temperature=0,max_tokens=96,context=1024))
    after=copy.deepcopy(before)
    after["model"]="candidate"
    after["comparison_identity"]["model_revision"]="c"*64
    after["rows"][0]["correct"]=False
    for row in after["rows"]:row.update(total_ms=4,ttft_ms=2)
    after["rows"][1].update(correct=True)
    return before,after


# Every mutation below leaves the historical comparison keys unchanged.
def mismatches():
    return {
        "engine":lambda x:x["comparison_identity"].update(engine_revision="engine-v2"),
        "config":lambda x:x["comparison_identity"].update(execution_config="different"),
        "model_digest":lambda x:x["comparison_identity"].update(model_revision="alias"),
        "route":lambda x:x["comparison_settings"].update(route="http://127.0.0.1:12346/api/chat"),
        "seed":lambda x:(x.update(seed=2),x["comparison_settings"].update(seed=2)),
        "temperature":lambda x:x["comparison_settings"].update(temperature=1),
        "token_cap":lambda x:x["comparison_settings"].update(max_tokens=64),
        "context":lambda x:x["comparison_settings"].update(context=2048),
        "scope":lambda x:x.update(scope="different"),
        "identity_missing":lambda x:x.pop("comparison_identity"),
        "resumed_flag_conflict":lambda x:x.update(sessions=2,timing_comparable=True),
        "contradictory_identity":lambda x:x.update(engine_revision="engine-v2"),
    }


class ComparisonContractTest(unittest.TestCase):
    def test_matched_pair(self):
        before,after=fixture()
        r=pinned_compare(before,after)
        self.assertTrue(r["comparison_verified"])
        self.assertTrue(r["timing_comparable"])
        self.assertEqual((r["gains"],r["regressions"],r["accuracy_change_pp"]),(1,1,0))
        self.assertEqual(r["paired_total"]["pairs"],24)
        self.assertEqual(r["paired_total"]["baseline_p95_ms"],8)
        self.assertEqual(r["paired_total"]["candidate_p95_ms"],4)

    def test_mismatch_rejected(self):
        before,after=fixture()
        for name,change in mismatches().items():
            with self.subTest(name=name):
                bad=copy.deepcopy(after);change(bad)
                with self.assertRaises(ValueError):pinned_compare(before,bad)

    def test_resumed_accuracy_without_latency_even_with_stale_values(self):
        before,after=fixture()
        after.update(sessions=2,timing_comparable=False)
        r=pinned_compare(before,after)
        self.assertTrue(r["comparison_verified"])
        self.assertEqual((r["gains"],r["regressions"]),(1,1))
        self.assertFalse(r["timing_comparable"])
        self.assertEqual(r["paired_total"]["pairs"],0)
        self.assertIsNone(r["paired_ttft"]["candidate_p95_ms"])

    def test_legacy_is_not_qualified(self):
        before,after=fixture()
        before.pop("comparison_identity");after.pop("comparison_settings")
        with self.assertRaises(ValueError):pinned_compare(before,after)
        r=compare_legacy(before,after)
        self.assertFalse(r["comparison_verified"])
        self.assertFalse(r["timing_comparable"])
        self.assertEqual(r["paired_total"]["pairs"],0)

    def test_wrong_seed_type_and_invalid_route(self):
        before,after=fixture()
        for change in (lambda x:x["comparison_settings"].update(seed=True),
                       lambda x:x["comparison_settings"].update(route="http://example.invalid/api/chat"),
                       lambda x:x["comparison_settings"].update(route="http://u:p@localhost/api/chat"),
                       lambda x:x["comparison_settings"].update(route="http://localhost/api/chat?x=1")):
            bad=copy.deepcopy(after);change(bad)
            with self.assertRaises(ValueError):pinned_compare(before,bad)

    def test_suite_and_case_match(self):
        before,after=fixture()
        for change in (lambda x:x.update(suite_sha256="d"*64),
                       lambda x:x["rows"][0].update(id=x["rows"][1]["id"]),
                       lambda x:x["rows"][0].update(domain="unknown")):
            bad=copy.deepcopy(after);change(bad)
            with self.assertRaises(ValueError):pinned_compare(before,bad)


if __name__=="__main__":
    unittest.main()
