"""Synthetic interrupted hand-off between chain verification and consumers."""
from copy import deepcopy
from itertools import combinations, permutations
import unittest

from history_overlap import audit_history
from lineage import ARTIFACTS, artifact_hashes, sha
from multigeneration import diagnose_chain, verify_chain, verified_exclusions
import test_multigeneration


def disruptions(chain):
    """All nonempty proper subsequences and nonidentity permutations."""
    for size in range(1, len(chain)):
        for items in combinations(chain, size):
            yield list(items)
    for items in permutations(chain):
        if list(items) != chain:
            yield list(items)


class Continuity(unittest.TestCase):
    def setUp(self):
        f = self.fixture = test_multigeneration.ChainTests()
        f.setUp()
        self.addCleanup(f.tearDown)
        self.receipt = f.full()
        self.calls = []

    def regenerate(self, report):
        shard = report["continuous_shard"]
        self.calls.append(shard)
        data = self.fixture.batch(report)
        for part in data.values():
            for row in part:
                row["prompt"] = str(row["key"])
        if shard == 4:
            # First test operand reuses the middle ancestor's training operand.
            data["test"][0]["key"] = (2, "train", 0)
        return data

    def consume(self, fn, receipt):
        return fn(self.fixture.r, receipt, self.regenerate, lambda r: r["key"])

    def reject(self, receipt):
        for fn in (verified_exclusions, audit_history):
            self.calls.clear()
            with self.assertRaises(ValueError):
                self.consume(fn, receipt)
            self.assertEqual(self.calls, [])

    def check_clean(self):
        before = deepcopy(self.receipt)
        rows, keys = self.consume(verified_exclusions, self.receipt)
        self.assertEqual((len(rows), len(keys)), (500, 499))
        self.assertIn((2, "train", 1), keys)
        self.assertEqual(self.calls, [4, 3, 2, 1, 0])
        self.calls.clear()
        audit = self.consume(audit_history, self.receipt)
        self.assertEqual(self.calls, [0, 1, 2, 3, 4])
        self.assertEqual(audit["current"]["test"]["cumulative_train"]["projected_hits"], 1)
        self.assertFalse(audit["evaluation_admitted"])
        self.assertEqual(before, self.receipt)

    def test_control(self):
        self.check_clean()

    def test_subsequences_and_permutations(self):
        variants = list(disruptions(self.receipt["chain"]))
        self.assertEqual(len(variants), 149)
        for i, items in enumerate(variants):
            with self.subTest(case=i):
                self.reject(dict(self.receipt, chain=items))

    def test_missing_duplicate_or_substituted(self):
        seq = self.receipt["chain"]
        for items in ([], seq[:2]+seq[3:], seq[:2]+seq[1:],
                      seq[:2]+[seq[3]]+seq[3:], seq+[seq[-1]]):
            self.reject(dict(self.receipt, chain=items))

    def test_v42_scope_and_wrapper_aliases(self):
        f = self.fixture
        for row in f.reports:
            row["evaluation_scope"] = "v42_project_traces"
        f.relink()
        f.previous["report_sha256"] = sha(f.p / "report.json")
        self.receipt = verify_chain(f.r, f.paths[-1].name, sha(f.paths[-1]/"report.json"),
                                    "r", f.previous, evaluation_scope="v42_project_traces")
        self.receipt.update(child=f.paths[-1].name, parent=f.paths[-2].name)
        self.check_clean()
        for field in ("child", "parent", "candidate", "root", "revision"):
            self.reject(dict(self.receipt, **{field: "other"}))

    def test_metadata_mismatch(self):
        for index in range(5):
            for field, value in (("shard", False), ("shard", 17), ("artifacts", {}),
                                 ("report_sha256", "0"*64)):
                changed = deepcopy(self.receipt)
                changed["chain"][index][field] = value
                self.reject(changed)

    def extend_fixture(self, depth):
        f = self.fixture
        for n in range(len(f.paths)+1, depth+1):
            path = f.r / f"continuous-{n:06}"
            (path / "adapter").mkdir(parents=True)
            for name in ARTIFACTS:
                (path / "adapter" / name).write_text(path.name + name)
            f.paths.append(path)
            f.reports.append(dict(f.base, prior_experimental=True, continuous_shard=n-1))
        f.parent["lineage"] = dict(schema=1, mode="fresh", parent=None,
                                   artifacts=artifact_hashes(f.p))
        f.relink()
        f.previous["report_sha256"] = sha(f.p / "report.json")
        self.receipt = f.full()

    def test_explicit_root_and_long_history(self):
        for depth in (10, 32):
            self.extend_fixture(depth)
            seq = self.receipt["chain"]
            self.assertEqual(len(self.consume(verified_exclusions, self.receipt)[0]), 100*depth)
            self.assertEqual(self.consume(audit_history, self.receipt)["train_presentations"],
                             80*depth)
            # Even if the endpoint name is adjusted, the last generation
            # cannot silently change from inherited to fresh.
            self.reject(dict(self.receipt, chain=seq[:-1], root=seq[-2]["run"]))
            for index in range(1, depth-1):
                self.reject(dict(self.receipt, chain=seq[:index]+seq[index+1:]))

    def test_first_broken_link(self):
        seq = self.receipt["chain"]
        for fn in (verified_exclusions, audit_history):
            with self.assertRaisesRegex(ValueError, "parent mismatch at index 1"):
                self.consume(fn, dict(self.receipt, chain=seq[:2]+seq[3:]))

    def test_diagnostic_status_alone_cannot_replace_verification(self):
        self.extend_fixture(10)
        f = self.fixture
        d = diagnose_chain(f.r, f.paths[-1].name, sha(f.paths[-1]/"report.json"), "r", {})
        self.assertFalse(d["independent_root_matched"])
        self.reject(dict(d, status="known_lineage_complete"))
