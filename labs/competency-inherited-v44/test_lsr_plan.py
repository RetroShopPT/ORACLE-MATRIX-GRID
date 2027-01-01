import json
import unittest

from bench_lsr_plan import baseline, example, run
from lsr_plan import checked_extension
from test_lsr_receipts import pin, raw


class PlanChecks(unittest.TestCase):
    def test_contract(self):
        old = run(baseline)
        self.assertEqual(len(old), 8)
        self.assertTrue(all(old.values()))
        self.assertEqual(run(checked_extension), {k: k == "valid" for k in old})

    def test_receipt_pins_still_mandatory(self):
        args, kw, data = example()
        for key in ("new_tip", "prior_tip", "new_pin", "plan_hash", "prior_pins"):
            bad = dict(kw, **{key: ["0"*64] if key == "prior_pins" else "0"*64})
            with self.assertRaises(ValueError):
                checked_extension(*args, plan_bytes=data, **bad)

    def test_plan_input_errors(self):
        args, kw, data = example()
        for invalid in (b"[]", b"{}", b"\xff", b" "*65537, data[:-1], data.replace(b'4,', b'NaN,', 1)):
            with self.assertRaises(ValueError):
                checked_extension(*args, plan_bytes=invalid, **dict(kw, plan_hash=pin(invalid)))

    def test_receipt_equivalence(self):
        args, kw, data = example()
        self.assertEqual(checked_extension(*args, plan_bytes=data, **kw),
                         baseline(*args, plan_bytes=data, **kw))

    def test_bom_and_untrusted_score(self):
        (xs, spec, blocks), kw, data = example()
        obj = dict(json.loads(data), synthetic=[999], model_evaluated=True)
        changed = b"\xef\xbb\xbf" + raw(obj)
        rows = [json.loads(b) for b in blocks]
        for row in rows:
            row["meta"]["plan_sha256"] = pin(changed)
        blocks = tuple(map(raw, rows))
        kw.update(prior_pins=[pin(blocks[0])], new_pin=pin(blocks[1]), plan_hash=pin(changed))
        self.assertIsNone(checked_extension(xs, spec, blocks, plan_bytes=changed, **kw)["score"])

    def test_numeric_type_alias(self):
        (xs, spec, blocks), kw, data = example()
        for values in ((xs, dict(spec, width=20.0), blocks), (xs[::-1], spec, blocks)):
            with self.assertRaises(ValueError):
                checked_extension(*values, plan_bytes=data, **kw)
        with self.assertRaises(ValueError):
            checked_extension(xs, spec, blocks, plan_bytes=data, **dict(kw, batch=4.0))
