import hashlib
import unittest

from bench_ext_alias import controls
from ext_alias import mentions, audit_replay


def audit(raw, rows=1):
    return audit_replay(raw, expected_sha256=hashlib.sha256(raw).hexdigest(),
                        expected_rows=rows)


class AliasTest(unittest.TestCase):
    def test_controls(self):
        for prompt, expected in controls():
            self.assertEqual(mentions(prompt), expected, prompt)

    def test_context(self):
        for prompt in ("m68k: ext.l D2", "ARM64: SXTH W0,W1",
                       "ARM64: SbFx W1, W30, #0x00, #0x010. Unsigned W1?",
                       "SBFM WZR,w0, 0, 0xF // review",
                       "sbfx w0,w2,#0,#15; sbfm w1,w3,#0,#15"):
            self.assertTrue(mentions(prompt), prompt)
        for prompt in ("sbfm x0,x1,#0,#15", "xsbfm w0,w1,#0,#15",
                       "sbfm w31,w0,#0,#15", "sbfx w0,w1,#0,#160",
                       "sbfx w0,w1,#0,#16+1", "sbfm w0,w1,#0,#15 - 1",
                       "ubfm w0,w1,#0,#15", "bfi w0,w1,#0,#16"):
            self.assertFalse(mentions(prompt), prompt)

    def test_escaped_json_and_once_per_row(self):
        raw = (b'{"prompt":"SBF\\u004d w1,w2,#0,#15"}\n'
               b'{"prompt":"SXTH w1,w2; SBFX w1,w2,#0,#16"}\n'
               b'{"prompt":"unrelated","answer":"SXTH"}\n')
        self.assertEqual(audit(raw, 3), dict(rows=3, literal=1, additional=1,
                                           clearance=False))

    def test_refuse_drift(self):
        raw = b'{"prompt":"EXT.L D0"}\n'
        with self.assertRaises(ValueError):
            audit_replay(raw.replace(b"D0", b"D1"), expected_rows=1,
                         expected_sha256=hashlib.sha256(raw).hexdigest())
        for bad in (raw[:-1], raw*2, b'{}\n', b'[]\n', b'{"prompt":false}\n',
                    b'{"prompt":"X","prompt":"Y"}\n', b'{"prompt":"\\xff"}\n',
                    b'{"prompt":"' + b"x"*1025 + b'"}\n'):
            with self.assertRaises(ValueError):
                audit(bad)
        with self.assertRaises(ValueError):
            audit(raw, True)
