"""Public synthetic decoding and isolation regressions."""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor

import model_probe as probe

STOP = b'{"done":true,"done_reason":"stop","eval_count":2,"eval_duration":2000000}'


class ReuseTests(unittest.TestCase):
    def test_encoding_fallback_and_unicode(self):
        value = {"message": {"content": "olá 😀", "thinking": "não visível"},
                 "done": False, "extension":{"count":3}}
        s = json.dumps(value,ensure_ascii=False)
        # parse_stream accepts these line objects historically; the uncommon
        # UTF-16/32 cases test compatibility, not a native NDJSON wire claim.
        for enc in ("utf-8","utf-8-sig","utf-16","utf-16-le","utf-16-be",
                    "utf-32","utf-32-le","utf-32-be"):
            with self.subTest(enc=enc):
                raw=s.encode(enc)
                result=probe.parse_stream([raw, STOP],"ollama",lambda:1)
                self.assertEqual(result["answer"],"olá 😀")
                self.assertTrue(result["completed"])
                self.assertEqual(result["tokens"],2)
        for raw in (s,bytearray(s.encode()),b'  '+s.encode()+b'\n'):
            self.assertEqual(probe.parse_stream([raw, STOP],"ollama")["answer"],"olá 😀")

    def test_error_after_good_frame(self):
        for bad in (b'{"message":{"content":"1","content":"2"}}',
                    b'{"extra":{"duplicate":1,"duplicate":2}}',
                    b'{"extra":NaN}',b'{"extra":-Infinity}',
                    b'{"message":{"content":false}}',
                    b'{"message":{"content":"\xff"}}',
                    b'{}{}',b'{'):
            with self.subTest(bad=bad), self.assertRaises((ValueError,UnicodeDecodeError)):
                probe.parse_stream([b'{"message":{"content":"good"}}',bad,STOP],"ollama")
        # No invalid result can poison the next independent stream.
        self.assertEqual(probe.parse_stream([b'{"message":{"content":"next"}}',STOP],
                                            "ollama")["answer"],"next")

    def test_concurrent_independent_streams(self):
        def run_one(i):
            data=json.dumps({"message":{"content":str(i)}}).encode()
            if i%7==0:
                with self.assertRaises(ValueError):
                    probe.parse_stream([data,b'{"a":1,"a":2}',STOP],"ollama")
                return None
            return probe.parse_stream([data,STOP],"ollama",lambda:1)["answer"]
        with ThreadPoolExecutor(max_workers=4) as executor:
            actual=list(executor.map(run_one,range(256)))
        self.assertEqual(actual,[None if i%7==0 else str(i) for i in range(256)])

    def test_no_private_payload_in_errors(self):
        with self.assertRaises(ValueError) as caught:
            probe.parse_stream([b'{"synthetic-marker":1,"synthetic-marker":2}',STOP],"ollama")
        self.assertNotIn("synthetic-marker",str(caught.exception))


if __name__=="__main__":
    unittest.main()
