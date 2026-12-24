"""Public synthetic fixtures: reject jointly incomplete/substituted reports."""
import copy
import unittest

from compare_reports import compare, compare_legacy, validate_coverage
from model_probe import cases, fingerprint
from test_comparison_contract import fixture, TEST_PIN, TEST_SEED


def recount(report):
    rows=report["rows"]
    report.update(total=len(rows),correct=sum(x["correct"] for x in rows),
                  complete=sum(x["completed"] for x in rows))


def mutations():
    def truncate(x):
        x["rows"].pop(-1);recount(x)
    def single(x):
        x["rows"]=x["rows"][:1];recount(x)
    def substitute(x):
        x["rows"][-1]["id"]="foreign-99"
    def relabel(x):
        x["rows"][-1]["domain"]="foreign"
    def add(x):
        x["rows"].append(dict(x["rows"][-1],id="extra-99"));recount(x)
    def different_seed(x):
        x.update(seed=TEST_SEED+1)
        x["comparison_settings"]["seed"]=TEST_SEED+1
    def alternate_suite(x):
        different_seed(x)
        x["suite_sha256"]=fingerprint(cases(TEST_SEED+1))
    return dict(truncated=truncate,one_case=single,substitution=substitute,
                domain=relabel,extra=add,wrong_hash=lambda x:x.update(suite_sha256="f"*64),
                wrong_seed=different_seed,unapproved_suite=alternate_suite)


class FrozenCoverageTest(unittest.TestCase):
    def test_equal_but_invalid_reports_rejected(self):
        for name,change in mutations().items():
            with self.subTest(name=name):
                a,b=fixture();change(a);change(b)
                with self.assertRaises(ValueError):
                    compare(a,b,expected_suite_sha256=TEST_PIN)

    def test_explicit_external_pin_required(self):
        a,b=fixture()
        for pin in (None,"",True,"f"*64):
            with self.assertRaises(ValueError):
                compare(a,b,expected_suite_sha256=pin)

    def test_full_suite_incomplete_response_retained(self):
        a,b=fixture()
        b["rows"][-1].update(correct=False,completed=False)
        recount(b)
        r=compare(a,b,expected_suite_sha256=TEST_PIN)
        self.assertTrue(r["comparison_verified"])
        self.assertTrue(r["frozen_coverage_verified"])
        self.assertEqual(r["cases"],24)
        self.assertEqual(r["candidate_complete"],23)
        self.assertEqual(r["paired_total"]["pairs"],23)
        self.assertEqual(r["coverage"],
            dict(cases=24,by_domain=dict(arm64=8,m68k=8,programming=4,pt=4)))

    def test_permutation_is_same_coverage(self):
        a,b=fixture();b["rows"].reverse()
        self.assertTrue(compare(a,b,expected_suite_sha256=TEST_PIN)["frozen_coverage_verified"])

    def test_legacy_coverage_not_attestation(self):
        a,b=fixture()
        a.pop("comparison_identity");b.pop("comparison_identity")
        self.assertEqual(validate_coverage(a,TEST_PIN)["cases"],24)
        self.assertFalse(compare_legacy(a,b)["comparison_verified"])
        self.assertFalse(compare_legacy(a,b)["frozen_coverage_verified"])
        with self.assertRaises(ValueError):compare(a,b,expected_suite_sha256=TEST_PIN)


if __name__=="__main__":
    unittest.main()
