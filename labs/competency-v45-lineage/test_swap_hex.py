import unittest
from swap_hex import convert, hex_rows, run_hex
from swap_pairs import build


def complete(text):
    return dict(text=text, complete=True)


class TestHex(unittest.TestCase):
    def test_bytes(self):
        xs = [(i << 24) | (255-i) for i in range(256)]
        for x in xs:
            buf = x.to_bytes(4, "big")
            labels = [buf[2:]+buf[:2], buf[2:], buf[:2]]
            for row, raw in zip(hex_rows([x]), labels):
                self.assertIn(f"0x{x:08X},", row["prompt"])
                self.assertEqual(row["answer"], raw.hex().upper())
                self.assertEqual(convert(row, complete(row["answer"])),
                                 ("exact", complete(str(int.from_bytes(raw, "big")))))

    def test_reject(self):
        row = hex_rows([0xA000D])[1]
        for s in ["000d", "000D\n", "0x0D", "00D", "0000D", " 00D", "０００Ｄ", "13"]:
            self.assertEqual(convert(row, complete(s)), ("format", complete("")))
        self.assertEqual(convert(row, complete("100D"))[0], "wrong")
        self.assertEqual(convert(row, dict(text="000D", complete=False))[0], "missing")
        with self.assertRaises(ValueError):
            convert(row, dict(text="000D", complete=1))

    def test_pairing(self):
        xs = [1, 0xDEAD0000, 0x80000001, 0xFFFF0001]
        rows, hrows = build(xs), hex_rows(xs)
        lookup = {r["prompt"]:r["answer"] for r in hrows}

        def generate(v, prompts):
            out = [complete(lookup[p]) for p in prompts]
            if v == "candidate" and "low" in prompts[0]:
                out[0] = complete("1")
            return out, dict(tokens=4, total_ms=2, first_step_ms=1)

        result = run_hex(xs, rows, hrows, generate, lambda: None)
        self.assertEqual(result["scores"]["baseline"]["assisted_correct"], 4)
        self.assertEqual(result["scores"]["candidate"]["first_low"], 1)
        self.assertEqual(result["changes"]["assisted"]["regression"], 1)
        self.assertEqual(result["diagnostics"]["candidate"]["low_format"], 1)
        with self.assertRaises(ValueError):
            run_hex(xs, rows, hrows[::-1], generate, lambda: None)
        with self.assertRaises(ValueError):
            run_hex(xs, rows, hrows, lambda *_: ([], {}), lambda: None)

    def test_one_bit_and_complement(self):
        for bit in range(32):
            for mask in (0, 0xFFFFFFFF):
                x = mask ^ (1 << bit)
                direct, low, high = hex_rows([x])
                expected = mask ^ (1 << ((bit + 16) % 32))
                self.assertEqual(direct["answer"], f"{expected:08X}")
                self.assertEqual(low["answer"] + high["answer"], direct["answer"])
