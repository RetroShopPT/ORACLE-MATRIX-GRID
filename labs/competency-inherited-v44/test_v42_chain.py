import unittest
import test_multigeneration
from lineage import sha
from multigeneration import verify_chain

class V42ScopeTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_multigeneration.ChainTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        for report in self.fixture.reports:
            report["evaluation_scope"] = "v42_project_traces"
        self.fixture.relink()
        self.fixture.previous["report_sha256"] = sha(self.fixture.p / "report.json")

    def verify(self, **kw):
        x = self.fixture
        return verify_chain(x.r, x.paths[-1].name, sha(x.paths[-1] / "report.json"),
                            "r", x.previous, **kw)

    def test_explicit_v42_scope_complete(self):
        self.assertEqual(len(self.verify(evaluation_scope="v42_project_traces")["chain"]), 5)

    def test_default_preserves_v44_only(self):
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.verify()

    def test_mixed_scope_rejected_even_with_relinked_hashes(self):
        self.fixture.reports[2]["evaluation_scope"] = "v44_m68k"
        self.fixture.relink()
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.verify(evaluation_scope="v42_project_traces")

    def test_unknown_scope_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported experiment scope"):
            self.verify(evaluation_scope="unknown")

    def test_practice_replay_rejected(self):
        self.fixture.reports[2]["practice_replay_ids"] = ["synthetic"]
        self.fixture.relink()
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.verify(evaluation_scope="v42_project_traces")
