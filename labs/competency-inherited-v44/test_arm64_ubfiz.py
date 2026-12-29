import json
import os
import subprocess
import unittest

from arm64_ubfiz import audit, parse, practice_alias, projection


def row(x, lo, width, split="train"):
    return dict(domain="arm64", family="arm64_native", split=split,
                prompt=f"ARM64: W0={x}. UBFIZ W1,W0,#{lo},#{width}. Unsigned W1?",
                answer=str((x % (2**width)) * (2**lo)))


def witness(cases):
    data = "".join(f"{x} {lo} {w}\n" for x, lo, w in cases)
    return list(map(int, subprocess.check_output(
        [os.environ["ARM64_UBFIZ_REFERENCE"]], input=data.encode(), timeout=8).splitlines()))


def unknown(_):
    return None


class UbfizTests(unittest.TestCase):
    def test_all_geometries(self):
        rows = [row(x, lo, w) for lo in range(32) for w in range(1, 33-lo)
                for x in (0, 1, 2**31, 2**32-1, 0xAAAAAAAA, 0x55555555)]
        self.assertEqual(audit(rows, unknown, witness)["independently_checked"], 3168)

    def test_high_bits_and_prior_union(self):
        rows = [row(3, 4, 8), row(259, 4, 8, "validation"), row(1, 1, 1, "validation"),
                row(515, 4, 8, "test"), row(515, 4, 8, "test"), row(7, 1, 1, "test"),
                row(6, 3, 8, "test")]
        d = audit(rows, unknown, witness)
        self.assertEqual(d["exact"]["test_rows_in_prior"], 0)
        self.assertEqual(d["effective"], dict(distinct=3, validation_rows_in_train=1,
            test_rows_in_train=2, test_rows_in_prior=3, test_keys_in_prior=2,
            test_keys_exclusive=1))
        self.assertNotIn("prompt", json.dumps(d))
        self.assertNotIn("answer", json.dumps(d))
        for flag in ("evaluation_admitted", "training", "full_corpus_clearance"):
            self.assertIs(d[flag], False)

    def test_same_answer_not_sufficient(self):
        cases = [row(3, 4, 8), row(6, 3, 8), row(3, 4, 7)]
        self.assertEqual(len({r["answer"] for r in cases}), 1)
        self.assertEqual(len(set(map(projection, cases))), 3)

    def test_practice_only_when_retained_bits_zero(self):
        for w in (8, 16):
            p = dict(prompt=f"W0=1, W1=3. bfi w0,w1,#0,#{w}. Unsigned W0?", answer="3")
            q = dict(p, prompt=p["prompt"].replace("W0=1", f"W0={1<<w}"), answer=str((1<<w)+3))
            self.assertEqual(practice_alias(p), projection(row(3, 0, w)))
            self.assertIsNone(practice_alias(q))
            self.assertIsNone(practice_alias(dict(p, answer=3)))
            self.assertIsNone(practice_alias(dict(p, domain="m68k")))
            d = audit([row(3, 0, w), row(3, 1, w, "test")], unknown, witness, practice=[p, q])
            self.assertEqual(d["practice_hit_rows"], dict(train=1, validation=0, test=0))
            self.assertEqual(d["practice_unprojected"], 1)

    def test_malformed_and_wrong_labels(self):
        r = row(1, 1, 8)
        bad = [row(1, 32, 1), row(0, 0, 0), row(0, 31, 2), row(2**32, 0, 32)]
        for a, b in (("=1", "=01"), ("=1", "=+1"), ("=1", "=١"), ("W0", "X0"),
                     ("UBFIZ", "BFI"), ("?", "?\n"), ("#1", "#-1"), ("#8", "#"+"9"*200)):
            bad.append(dict(r, prompt=r["prompt"].replace(a, b)))
        for v in bad:
            self.assertIsNone(parse(v))
        for v in bad + [dict(r, answer=a) for a in (None, True, 2, "02", "1")]:
            with self.assertRaises(ValueError):
                audit([r, v], unknown, witness)

    def test_fail_closed(self):
        r = row(1, 0, 1)
        for obj in ([], [None], [dict(r, split="other")], [dict(r, domain="m68k")]):
            with self.assertRaises(ValueError):
                audit(obj, unknown, witness)
        for invalid in ([], [1, 1], [True], ["1"], [0]):
            with self.assertRaises(ValueError):
                audit([r], unknown, lambda _: invalid)

    def test_preserve_baseline_and_unknown(self):
        r = row(1, 0, 1)
        rows = [r, dict(r, family="other"), row(0, 1, 8)]
        d = audit(rows, lambda v: 0 if v is r else None, witness)
        self.assertEqual((d["baseline_known"], d["candidate_known"], d["remaining_unknown"]),
                         (1, 2, 1))

    def test_reference_bad_input(self):
        for bad in (b"0 1 32", b"4294967296 1 1", b"0 32 1", b"1 0 0", b"0 1 1\x00",
                    b"1 -1 1", b"2 1 1 x", b"9"*128):
            with self.assertRaises(subprocess.CalledProcessError):
                subprocess.run([os.environ["ARM64_UBFIZ_REFERENCE"]], input=bad,
                               capture_output=True, timeout=5, check=True)
