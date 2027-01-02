import hashlib
import json
import unittest

from dataset_identity import reconcile


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def make_rows():
    for d in ("arm64", "m68k", "c"):
        for f in ("sequence", "bits", "control", "arithmetic"):
            for i in range(300):
                a, b = i, 65535 - i
                name = f"{d}/{f}/{i}"
                label = {
                    "bits": 255,
                    "arithmetic": divmod(a*b, 65536)[1] if d == "c" else 65535,
                    "control": b-a if d == "c" else b,
                    "sequence": sum(a+j*b for j in range(4)) if d == "c" else (a << 2)+b,
                }[f]
                yield dict(domain=d, family=f, id=name, prompt="Questão " + name,
                           split="train" if i < 240 else "validation" if i < 270 else "test",
                           operands=[a, b], answer=str(label))


def fixture(rows, ending=b"\r\n"):
    raw = b"".join(json.dumps(r, ensure_ascii=False).encode() + ending for r in rows)
    # Construct the expected array independently, one sorted object at a time.
    records = [json.dumps(dict(sorted(r.items())), separators=(",", ":")) for r in rows]
    return raw, sha(("[" + ",".join(records) + "]").encode())


def check(raw, pin):
    return reconcile(raw, file_sha256=sha(raw), ordered_sha256=pin)


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.rows = list(make_rows())
        self.raw, self.pin = fixture(self.rows)

    def test_scopes(self):
        result = check(self.raw, self.pin)
        self.assertFalse(result["clearance"])
        self.assertEqual(result["splits"], dict(train=2880, validation=360, test=360))
        self.assertNotEqual(result["ordered_sha256"], result["file_sha256"])
        self.assertNotIn("Quest", repr(result))

    def test_wrong_scope(self):
        with self.assertRaisesRegex(ValueError, "ordered"):
            check(self.raw, sha(self.raw))
        with self.assertRaisesRegex(ValueError, "file"):
            reconcile(self.raw, file_sha256=self.pin, ordered_sha256=self.pin)

    def test_reformatting_needs_new_file_pin(self):
        lf, pin = fixture(self.rows, b"\n")
        self.assertEqual(pin, self.pin)
        with self.assertRaisesRegex(ValueError, "file"):
            reconcile(lf, file_sha256=sha(self.raw), ordered_sha256=self.pin)
        self.assertTrue(check(lf, pin)["identity_verified"])

    def test_wrong_order(self):
        self.rows.reverse()
        with self.assertRaisesRegex(ValueError, "ordered"):
            check(fixture(self.rows)[0], self.pin)

    def test_split_swap_keeps_counts(self):
        self.rows[0]["split"], self.rows[240]["split"] = "validation", "train"
        with self.assertRaisesRegex(ValueError, "ordered"):
            check(fixture(self.rows)[0], self.pin)

    def test_even_fresh_pins_do_not_validate_bad_data(self):
        for k, v in (("answer", "0"), ("operands", [False, 65535]),
                     ("id", self.rows[1]["id"]), ("prompt", self.rows[1]["prompt"]),
                     ("split", "test"), ("family", "invented")):
            with self.subTest(k=k), self.assertRaises(ValueError):
                check(*fixture([{**self.rows[0], k:v}, *self.rows[1:]]))

    def test_ambiguous_or_incomplete(self):
        for blob in (self.raw.replace(b"{", b'{"answer":"1",', 1),
                     self.raw[:-1], self.raw + b"\n", self.raw.replace(b"{", b"\xff", 1)):
            with self.assertRaises(ValueError):
                check(blob, self.pin)

    def test_bounds(self):
        for blob in (b"", b"x"*4_000_001, bytearray(self.raw)):
            with self.assertRaises(ValueError):
                check(blob, self.pin)
        with self.assertRaises(ValueError):
            check(self.raw, "x"*64)
