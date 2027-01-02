import hashlib
import unittest
from bench_ccr_evidence import DATA, REPORT, VECTORS, report, benchmark, scenario
from ccr_evidence import prepare


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.files = {REPORT: report(), VECTORS: DATA}
        self.calls = []

    def result(self, read=None, now=11):
        return prepare(read or self.files.__getitem__, lambda: self.calls.append("warmup"),
                       lambda rows: self.calls.append("build") or len(rows), lambda: now)

    def test_control(self):
        accepted = self.result()
        self.assertEqual((accepted.reason, accepted.batch, accepted.digest),
                         ("prepared", 12800, hashlib.sha256(DATA).hexdigest()))
        self.assertEqual(self.calls, ["warmup", "build"])

    def test_benchmark(self):
        self.assertEqual(benchmark(), {
            "baseline": {"correct": 2, "failed_unexpected": 4, "prepared_unexpected": 6},
            "prepare": {"correct": 12}})

    def test_stage_reasons_and_no_result_leakage(self):
        for phase in ("warmup", "build"):
            for name, why in [("negative", "negative_report"), ("broken", "unreadable_json"),
                              ("expired", "freshness"), ("replacement", "replaced_report"),
                              ("new_vectors", "vector_digest")]:
                with self.subTest(phase=phase, name=name):
                    result = scenario(prepare, name, phase)
                    self.assertEqual((result.reason, result.batch, result.digest), (why, None, None))

    def test_strict_metadata(self):
        for raw in (b"[]", b'{"ok": false, "ok": true}', report(ok=1),
                    report(comparisons=64000.0), report(comparisons=63999),
                    report(time=True), report(time=float("nan")), report(time=-1),
                    report(time=10**100), report(sha=None), b"\xff"):
            self.files[REPORT] = raw
            self.assertNotEqual(self.result().reason, "prepared")
        self.assertEqual(self.calls, [])

    def test_window(self):
        for now in [9, 10810, float("inf"), float("nan")]:
            self.assertEqual(self.result(now=now).reason, "freshness")
        for now in [10, 10809.999]:
            self.assertEqual(self.result(now=now).reason, "prepared")

    def test_read_failure(self):
        def read(name):
            raise FileNotFoundError("missing")
        self.assertEqual(self.result(read).reason, "read_error")
        self.assertEqual(self.calls, [])

    def test_publish_between_reads(self):
        def read(name):
            if name == VECTORS:
                self.files[REPORT] = report(time=11)
            return self.files[name]
        self.assertEqual(self.result(read).reason, "unstable_report")
        self.assertFalse(self.calls)

    def test_bad_rows(self):
        for raw in (b"[]", b'{}', b'[', b'null'):
            self.files.update({VECTORS: raw, REPORT: report(raw)})
            self.assertNotEqual(self.result().reason, "prepared")
        self.assertFalse(self.calls)

    def test_domain_errors_still_fail(self):
        def invalid(*args):
            raise ValueError("opcode order")
        for warmup, build in ((invalid, len), (lambda: None, invalid)):
            with self.assertRaisesRegex(ValueError, "opcode order"):
                prepare(self.files.__getitem__, warmup, build, lambda: 10)

    def test_invalidated_before_builder(self):
        def fail():
            self.files[REPORT] = report(ok=False)
        outcome = prepare(self.files.__getitem__, fail, self.fail, lambda: 10)
        self.assertEqual(outcome.reason, "negative_report")

    def test_replacement_same_vectors(self):
        def refresh():
            self.files[REPORT] = report(time=11)
        outcome = prepare(self.files.__getitem__, refresh, self.fail, lambda: 11)
        self.assertEqual(outcome.reason, "replaced_report")


if __name__ == "__main__":
    unittest.main()
