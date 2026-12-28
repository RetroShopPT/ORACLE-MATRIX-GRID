"""Original synthetic multi-suffix restart regression; no corpus or model."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from checkpoint_pins import AggregateAnchor, capture_pin, recover_pinned
from numeric_overlap import Screen
from overlap_journal import verify_journal
from resumable_overlap import Snapshot, decode, digest, encode
from test_resume_directory import write_case


def synthetic():
    # Different input formats and pairs distributed across eight batches.
    candidates = [(f"synthetic-{i}", f"Calculate synthetic pair {i}",
                   0x8100 + i, 0x3100 + i) for i in range(8)]
    rows = []
    for batch in range(8):
        for index in range(12):
            rows.append({"prompt": f"ADD.W ${0x8100+batch:04x} ${0x3100+batch:04x}"
                         if index == 5 else f"unrelated {index}",
                         "output": "synthetic"})
    raw = b"".join(encode(row) for row in rows)
    snapshot = Snapshot(raw, 0, "a" * 64, candidates)
    receipts = []
    for _ in range(8):
        previous = receipts[-1] if receipts else None
        tip = digest(previous) if previous else None
        receipts.append(encode(snapshot.advance(previous, tip=tip, max_lines=12)))
    return snapshot, receipts, rows


class MultiSuffixTest(unittest.TestCase):
    def setUp(self):
        self.snap, self.receipts, self.rows = synthetic()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.journal = self.root / "journal"
        self.authority = self.root / "authority"
        self.journal.mkdir()
        self.authority.mkdir()
        manifest = write_case(self.journal, self.snap, self.receipts[:4])
        self.kw = dict(run_sha256="b" * 64,
                       manifest_sha256=manifest["manifest_sha256"],
                       anchor=AggregateAnchor(4, digest(self.receipts[3]), "c" * 64))

    def inventory(self):
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}

    def recover(self):
        return recover_pinned(self.snap, self.journal, self.authority, **self.kw)

    def publish(self, n):
        # Same exact pathway: full reference and incremental shadow before pin.
        prior = self.recover()
        raw = encode(self.snap.advance(prior.previous, tip=prior.tip, max_lines=12))
        self.assertEqual(raw, self.receipts[n-1])
        new_tip = digest(raw)
        reference = verify_journal(self.snap, self.receipts[:n], new_tip)
        self.assertEqual(prior.verifier.append(raw, new_tip), reference)
        path = self.journal / prior.next_name
        with path.open("xb") as file:
            file.write(raw)
        pin = capture_pin(self.snap, self.journal, self.authority,
                          verified_count=n, verified_tip=new_tip, **self.kw)
        self.assertEqual(digest((self.authority / f"pin-{n:04}.json").read_bytes()), pin)
        self.assertEqual(self.recover().summary(), reference)
        return reference

    def test_multiple_forward_pins_and_independent_process(self):
        initial = self.inventory()
        for n in (5, 6, 7):
            self.publish(n)
        self.assertTrue(all(self.inventory()[k] == v for k, v in initial.items()))
        before = self.inventory()
        # A separate process rebuilds the snapshot and verifier, no shared cache.
        code = """from pathlib import Path
import sys
from checkpoint_pins import AggregateAnchor,recover_pinned
from resumable_overlap import digest,encode
from test_multiple_anchor_suffixes import synthetic
snap,receipts,_=synthetic()
prefix=recover_pinned(snap,Path(sys.argv[1]),Path(sys.argv[2]),
    run_sha256='b'*64,manifest_sha256=sys.argv[3],
    anchor=AggregateAnchor(4,digest(receipts[3]),'c'*64))
sys.stdout.buffer.write(encode(dict(summary=prefix.summary(),next_name=prefix.next_name)))
"""
        child = subprocess.run([sys.executable, "-B", "-c", code,
                                str(self.journal), str(self.authority),
                                self.kw["manifest_sha256"]],
                               cwd=Path(__file__).parent, check=True,
                               stdout=subprocess.PIPE, timeout=20)
        result = decode(child.stdout)
        self.assertEqual(result["summary"], verify_journal(self.snap, self.receipts[:7],
                                                          digest(self.receipts[6])))
        self.assertEqual(result["next_name"], "chunk-0008.json")
        self.assertEqual(self.inventory(), before)
        complete = self.publish(8)
        direct = Screen(self.snap.candidates)
        for row in self.rows:
            direct.add(row)
        self.assertTrue(complete["complete"])
        self.assertFalse(complete["clearance"])
        self.assertEqual(complete["numeric_rejected"], len(direct.numeric))
        self.assertEqual(complete["rows"], len(self.rows))

    def test_unpinned_third_suffix_is_not_adopted(self):
        self.publish(5)
        self.publish(6)
        (self.journal / "chunk-0007.json").write_bytes(self.receipts[6])
        before = self.inventory()
        with self.assertRaises(ValueError):
            self.recover()
        self.assertEqual(self.inventory(), before)

    def test_corrupted_middle_pin_cannot_be_bypassed_by_valid_tip(self):
        for n in (5, 6, 7):
            self.publish(n)
        path = self.authority / "pin-0006.json"
        value = decode(path.read_bytes())
        value["previous_pin_sha256"] = "d" * 64
        path.write_bytes(encode(value))
        before = self.inventory()
        with self.assertRaises(ValueError):
            self.recover()
        self.assertEqual(self.inventory(), before)


if __name__ == "__main__":
    unittest.main()
