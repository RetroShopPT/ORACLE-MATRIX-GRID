from collections import Counter
import unittest
from swap_stop_audit import observe


class StopAudit(unittest.TestCase):
    def setUp(self):
        self.counts = Counter()

    def call(self, ids, n, complete, tokenizer=11):
        item = {"complete": complete, "text": "PRIVATE"}
        out, count = observe(ids, [10], 10, 4, [10, 11, 12], None,
                             tokenizer_eos=tokenizer, counts=self.counts,
                             evidence=lambda *args: (item, n))
        self.assertIs(out, item)
        self.assertEqual(n, count)

    def test_padding_is_not_payload(self):
        self.call([1, 10, 10, 10], 2, True)
        self.call([1, 10, 10, 10], 2, True, tokenizer=10)
        self.assertEqual(self.counts, {"generation_eos/clean": 2})

    def test_same_score_different_reasons(self):
        self.call([1, 2, 3, 4], 4, False)
        self.call([1, 2, 3, 11], 4, False)
        self.call([1, 11, 10], 3, False)
        self.call([1, 12, 10], 3, False)
        self.call([1], 1, False)
        self.assertEqual(self.counts, {"at_limit/clean": 1, "short/clean": 1,
                         "at_limit/tokenizer_eos_present": 1,
                         "generation_eos/tokenizer_eos_present": 1,
                         "generation_eos/other_control": 1})

    def test_fail_closed(self):
        for args in (([1], 0, False), ([1], True, False), ([1, 2], 1, False),
                     ([1, 10], 2, False), ([11, 10], 2, True), ([1], 1, False, 20)):
            with self.assertRaises(ValueError):
                self.call(*args)
        self.assertFalse(self.counts)


if __name__ == "__main__":
    unittest.main()
