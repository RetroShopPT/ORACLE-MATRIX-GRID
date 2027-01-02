import unittest
import test_verify_ollama_manifest as fixtures
from unittest.mock import patch, Mock
from verify_engine_identity import pinned_catalog, verify_engine_identity

PIN = "a" * 64
NAME = "demo:8b"
GOOD = {"models": [{"name": NAME, "digest": PIN}]}
CHANGED = {"models": [{"name": NAME, "digest": "b" * 64}]}


class EngineIdentityTests(unittest.TestCase):
    def run_with(self, effects, guard=lambda: None):
        reader = Mock(side_effect=effects)
        with patch("verify_engine_identity.verify", return_value={"verified": True}) as hashing:
            result = verify_engine_identity("unused", "demo", "8b", PIN, reader, guard)
            return result, reader.call_count, hashing.call_count

    def test_normal(self):
        r, reads, hashes = self.run_with([GOOD, GOOD])
        self.assertEqual((reads, hashes, r["catalog_attempts_after"]), (2, 1, 1))

    def test_initial_timeout(self):
        r, reads, hashes = self.run_with([TimeoutError(), GOOD, GOOD])
        self.assertEqual((reads, hashes, r["catalog_attempts_before"]), (3, 1, 2))

    def test_final_timeout_baseline_and_candidate(self):
        baseline = Mock(side_effect=[GOOD, TimeoutError(), GOOD])
        self.assertEqual(baseline(), GOOD)
        with self.assertRaises(TimeoutError):
            baseline()
        r, reads, hashes = self.run_with([GOOD, TimeoutError(), GOOD])
        self.assertEqual((reads, hashes, r["catalog_attempts_after"]), (3, 1, 2))

    def test_final_timeout_twice(self):
        with self.assertRaises(TimeoutError):
            self.run_with([GOOD, TimeoutError(), TimeoutError()])

    def test_initial_timeout_twice_never_hash(self):
        with patch("verify_engine_identity.verify") as hashing:
            with self.assertRaises(TimeoutError):
                verify_engine_identity("unused", "demo", "8b", PIN,
                                       Mock(side_effect=[TimeoutError(), TimeoutError()]), lambda: None)
            hashing.assert_not_called()

    def test_changed_digest_no_retry(self):
        reader = Mock(side_effect=[GOOD, CHANGED, GOOD])
        with patch("verify_engine_identity.verify", return_value={}):
            with self.assertRaises(ValueError):
                verify_engine_identity("unused", "demo", "8b", PIN, reader, lambda: None)
        self.assertEqual(reader.call_count, 2)

    def test_timeout_then_changed_rejected(self):
        with self.assertRaises(ValueError):
            self.run_with([GOOD, TimeoutError(), CHANGED])

    def test_duplicates_missing_and_malformed(self):
        for d in ({"models": GOOD["models"] * 2}, {"models": []},
                  {"models": [None]}, {"models": None}, None):
            with self.subTest(d=d):
                reader = Mock(return_value=d)
                with self.assertRaises(ValueError):
                    pinned_catalog(reader, NAME, PIN, lambda: None)
                reader.assert_called_once()

    def test_non_timeout_not_retried(self):
        reader = Mock(side_effect=OSError("other failure"))
        with self.assertRaises(OSError):
            pinned_catalog(reader, NAME, PIN, lambda: None)
        reader.assert_called_once()

    def test_guard_interrupts_retry(self):
        reader = Mock(side_effect=[TimeoutError(), GOOD])
        guard = Mock(side_effect=[None, RuntimeError("lease lost")])
        with self.assertRaisesRegex(RuntimeError, "lease lost"):
            pinned_catalog(reader, NAME, PIN, guard)
        reader.assert_called_once()

    def test_guard_after_catalog(self):
        reader = Mock(return_value=GOOD)
        guard = Mock(side_effect=[None, RuntimeError("interactive")])
        with self.assertRaisesRegex(RuntimeError, "interactive"):
            pinned_catalog(reader, NAME, PIN, guard)

    def test_invalid_pin(self):
        reader = Mock()
        with self.assertRaises(ValueError):
            pinned_catalog(reader, NAME, "not-digest", lambda: None)
        reader.assert_not_called()


class IntegrationTests(unittest.TestCase):
    setUp = fixtures.VerifyTests.setUp
    path = fixtures.VerifyTests.path
    blob = fixtures.VerifyTests.blob
    # Reuse the real wrapped-store fixture, not a mock of the hashing code.
    def test_integration_final_timeout(self):
        good = {"models": [{"name": NAME, "digest": self.digest}]}
        reader = Mock(side_effect=[good, TimeoutError(), good])
        info = verify_engine_identity(self.root, "demo", "8b", self.digest,
                                      reader, lambda: None)
        self.assertEqual(info["payload_blobs"], 3)
        self.assertEqual(info["catalog_attempts_after"], 2)

    def test_integration_corrupt_weight(self):
        self.path(self.weight).write_bytes(b"x" * self.weight["size"])
        good = {"models": [{"name": NAME, "digest": self.digest}]}
        reader = Mock(return_value=good)
        with self.assertRaisesRegex(ValueError, "SHA256"):
            verify_engine_identity(self.root, "demo", "8b", self.digest,
                                   reader, lambda: None)
        reader.assert_called_once()


if __name__ == "__main__":
    unittest.main()
