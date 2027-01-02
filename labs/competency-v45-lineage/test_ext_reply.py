"""Synthetic regressions only. These inputs are ineligible for training."""
import unittest

from ext_reply import classify


class ReplyTests(unittest.TestCase):
    def test_all_words_and_both_halves(self):
        for word in range(65536):
            d0 = ((word ^ 0xaaaa) << 16) | word
            value = int.from_bytes(word.to_bytes(2, "big"), "big", signed=True) % 2**32
            for mask, label in ((0, "exact"), (1, "low"), (65536, "upper"),
                                (0xffffffff, "low")):
                reply = f"RXABCDEF {value ^ mask:08X}"
                self.assertEqual(classify(d0, "RXABCDEF", reply), label)

    def test_echo_is_insufficient(self):
        tag = "RX0012AB"
        for tail in ("", " ", " FFFF80", " FFFF800", "  FFFF8001",
                     " ffff8001", " 0xFFFF8001", " FFFF8001!", " FFFF800１",
                     " FFFF8001\nFFFF8001", " FFFF8001" + " " * 512):
            self.assertEqual(classify(0x8001, tag, tag + tail), "format")
        for prefix in ("", "RX0012AC", "answer " + tag, tag + "X"):
            self.assertEqual(classify(0x8001, tag, prefix + " FFFF8001"), "challenge")
        for bad in (None, 42, False, [], {}):
            self.assertEqual(classify(0x8001, tag, bad), "format")

    def test_preserve_stripped_exact_scoring(self):
        self.assertEqual(classify(0xffffffff, "RX123456",
                                  " \nRX123456 FFFFFFFF\r\n"), "exact")

    def test_reject_invalid_reference(self):
        for d0 in (True, -1, 2**32, 0.0, None):
            with self.assertRaises(ValueError):
                classify(d0, "RX123456", "")
        for tag in ("", "RX12345", "RX1234567", "RX12345a", "RX12345４", None):
            with self.assertRaises(ValueError):
                classify(0, tag, "")
