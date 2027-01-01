import json
import unittest

from bench_lsr_extension import series, twice
from lsr_extension import extension
from test_lsr_receipts import pin, raw


class Extension(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = list(series())

    def reject(self, args, kw):
        for fn in (twice, extension):
            with self.assertRaises(ValueError):
                fn(*args, **kw)

    def test_all_prefixes(self):
        for n, (args, kw) in enumerate(self.examples, 2):
            result = extension(*args, **kw)
            self.assertEqual(result, twice(*args, **kw))
            self.assertEqual(result["completed"], n * 20)
            self.assertEqual(result["score"] is None, n < 30)

    def test_conflicting_external_values(self):
        for args, kw in self.examples:
            for field in ("new_tip", "prior_tip", "new_pin", "plan_hash"):
                self.reject(args, dict(kw, **{field: "0"*64}))
            pins = kw["prior_pins"]
            self.reject(args, dict(kw, prior_pins=(*pins[:-1], "0"*64)))

    def test_missing_extra_duplicate_and_reordered(self):
        (xs, spec, data), kw = self.examples[2]
        for rows in (data[:-1], data + (data[-1],), data[::-1], data[:2] * 2):
            self.reject((xs, spec, rows), kw)
        self.reject((xs, spec, data[-1:]), dict(kw, prior_pins=()))

    def test_metadata_changes(self):
        (xs, spec, data), kw = self.examples[-1]
        for i, block in enumerate(data):
            obj = json.loads(block)
            obj["meta"]["peak_bytes"] += 1
            self.reject((xs, spec, data[:i]+(raw(obj),)+data[i+1:]), kw)

    def test_cross_boundary_overlap_even_with_new_pin(self):
        (xs, spec, data), kw = self.examples[2]
        obj = json.loads(data[-1])
        obj["meta"]["started"] = json.loads(data[-2])["meta"]["started"]
        obj["meta"]["finished"] = json.loads(data[-2])["meta"]["finished"]
        block = raw(obj)
        self.reject((xs, spec, (*data[:-1], block)), dict(kw, new_pin=pin(block)))

    def test_duplicate_previous_even_with_new_pin(self):
        (xs, spec, data), kw = self.examples[0]
        block = data[-1].replace(b'"previous":', b'"previous":"x","previous":')
        self.reject((xs, spec, (data[0], block)), dict(kw, new_pin=pin(block)))

    def test_bom_preserved(self):
        (xs, spec, data), kw = self.examples[0]
        block = b"\xef\xbb\xbf" + data[-1]
        args = xs, spec, [data[0], block]
        kw = dict(kw, new_pin=pin(block))
        self.assertEqual(extension(*args, **kw), twice(*args, **kw))
