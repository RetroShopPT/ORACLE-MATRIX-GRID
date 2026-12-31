from copy import deepcopy
import unittest
from lsr_pairs import carry, compare, controls, digest, verify_batch


class Pairs(unittest.TestCase):
    def setUp(self):
        self.rows = [[(i*10+b, str(b)) for i in range(10)] for b in (0, 1)]
        self.pairs = controls(range(20), 2, 33)

    def test_comparison(self):
        result = compare(self.rows, self.pairs)
        self.assertEqual(result["constant_train"], 2)
        self.assertEqual(result["test_hits"] + result["validation_hits"], 4)
        self.assertEqual(result["paired_hits"], 2)
        self.assertEqual(result["reference_hits"], 4)

    def test_unbalanced_not_assumed(self):
        self.rows[0][1] = self.rows[1][1]
        self.rows[1][9] = self.rows[0][9]
        result = compare(self.rows, self.pairs)
        self.assertEqual((result["constant_train"], result["test_hits"]), (1, 1))

    def test_negative_controls(self):
        for bad in ([10,11,44,45], [20,21,65556,65557], [20,65557,40,41], [20,21]):
            with self.assertRaises(ValueError):
                compare(self.rows, bad)

    def test_wrong_label(self):
        self.rows[0][-1] = (18, "1")
        with self.assertRaises(ValueError):
            compare(self.rows, self.pairs)

    def test_bounds(self):
        for bad in (-1, True, 2**32, 1.0, "0"):
            with self.assertRaises(ValueError):
                carry(bad)
        self.assertEqual([carry(x) for x in (0, 1, 65536, 2**32-1)], [0,1,0,1])

    def test_exclusion_and_reproducibility(self):
        pairs = controls([65536, 65539], 32766, 42)
        self.assertEqual(pairs, controls([3, 0], 32766, 42))
        self.assertEqual({x % 65536 for x in pairs}, set(range(4,65536)))
        with self.assertRaises(ValueError):
            controls([0], 32768, 42)

    def test_order_and_membership(self):
        batch = {s: [dict(id=s+str(i), split=s, domain="m68k") for i in range(n)]
                 for s, n in (("train",80), ("validation",10), ("test",10))}
        r = dict(continuous_shard=0, train_shards=[0], train=80, epochs=1,
                 train_presentations=80, practice_replay_ids=[], batch_sha256=digest(batch),
                 batch_split_sha256={s: digest(sorted(x["id"] for x in rows))
                                     for s, rows in batch.items()})
        verify_batch(r, batch)
        changed = deepcopy(batch)
        changed["train"].reverse()
        with self.assertRaises(ValueError):
            verify_batch(r, changed)
        with self.assertRaises(ValueError):
            verify_batch(dict(r, batch_split_sha256={}), batch)
        with self.assertRaises(ValueError):
            verify_batch(dict(r, practice_replay_ids=["a"]), batch)
