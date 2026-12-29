from copy import deepcopy
import json
import unittest

from arm64_group_holdout import compare, digest, verified_batch
from test_arm64_ubfiz import row, witness


class Groups(unittest.TestCase):
    def setUp(self):
        self.rows = [row(3, 4, 8), row(259, 4, 8, "validation"),
                     row(515, 4, 8, "test"), row(6, 3, 8, "test")]
        self.history = [dict(train=self.rows[:1], validation=self.rows[1:2], test=self.rows[2:])]

    def test_paired(self):
        before = deepcopy(self.rows)
        d = compare(self.rows, self.history, [], 42, witness)
        a, b = d["baseline"], d["candidate"]
        self.assertEqual(self.rows, before)
        self.assertEqual(a["overlap"]["test_rows_in_train"], 1)
        self.assertEqual(a["exclusive_test_in_observed_evaluation"], 1)
        self.assertEqual(a["test_in_observed_training"], 1)
        self.assertEqual(a["test_in_observed_evaluation"], 2)
        self.assertEqual(b["evaluation_in_blocked"], 0)
        self.assertEqual(b["overlap"]["test_rows_in_train"], 0)
        self.assertEqual(b["overlap"]["validation_rows_in_train"], 0)
        self.assertEqual(b["test_groups"], 2)
        self.assertEqual(a["geometry_sha256"], b["geometry_sha256"])
        self.assertEqual(a["split_sha256"]["train"], b["split_sha256"]["train"])
        for flag in ("training", "model_evaluated", "full_corpus_clearance",
                     "evaluation_admitted", "lineage_verified"):
            self.assertIs(d[flag], False)
        for word in ("prompt", "answer", "W0="):
            self.assertNotIn(word, json.dumps(d))

    def test_repeatable(self):
        run = lambda seed: compare(self.rows, self.history, [], seed, witness)
        self.assertEqual(run(0), run(0))
        self.assertNotEqual(run(0)["candidate"], run(1)["candidate"])
        for bad in (-1, 2**32, False, None):
            with self.assertRaises(ValueError):
                run(bad)

    def test_capacity_includes_history(self):
        rows = [row(0, 0, 2, s) for s in ("train", "validation", "test")]
        previous = dict(train=[row(1, 0, 2)], validation=[], test=[])
        self.assertEqual(compare(rows, [previous], [], 2, witness)["candidate"]["test_groups"], 1)
        previous["train"].append(row(2, 0, 2))
        with self.assertRaisesRegex(ValueError, "insufficient"):
            compare(rows, [previous], [], 2, witness)

    def test_practice_alias_uses_capacity(self):
        rows = [row(i, 0, 8) for i in range(254)] + [row(0, 0, 8, "validation"), row(0, 0, 8, "test")]
        p = dict(prompt="W0=0, W1=255. BFI W0,W1,#0,#8. Unsigned W0?", answer="255")
        with self.assertRaisesRegex(ValueError, "insufficient"):
            compare(rows, self.history, [p], 9, witness)

    def test_reject_invalid_evidence(self):
        for history in ([], [{}], [dict(self.history[0], train=self.rows)]):
            with self.assertRaises(ValueError):
                compare(self.rows, history, [], 1, witness)
        with self.assertRaises(ValueError):
            compare(self.rows[:-2], self.history, [], 1, witness)
        with self.assertRaises(ValueError):
            compare(self.rows + [dict(self.rows[0], answer="0")], self.history, [], 1, witness)

    def test_reference_checks_both_arms(self):
        calls = []
        def check(cases):
            calls.append(cases)
            return witness(cases) if len(calls) == 1 else [0]*len(cases)
        with self.assertRaisesRegex(ValueError, "mismatch"):
            compare(self.rows, self.history, [], 1, check)
        self.assertEqual(len(calls), 2)

    def test_report_binding(self):
        items = [dict(row(i, 4, 8, "train" if i < 80 else "validation" if i < 90 else "test"),
                      id=str(i)) for i in range(100)]
        parts = {s: [r for r in items if r["split"] == s] for s in self.history[0]}
        info = dict(domain="arm64", evaluation_scope="v42_project_traces", revision="rev",
                    train=80, train_presentations=80, optimizer_updates=40,
                    practice_replay_ids=[], continuous_shard=0, train_shards=[0],
                    bank_sha256="bank", batch_sha256=digest(parts),
                    batch_split_sha256={s: digest(sorted(r["id"] for r in part))
                                        for s, part in parts.items()})
        def bind(data):
            return verified_batch(data, items, "bank", "rev")
        self.assertEqual(bind(info), parts)
        for field in ("optimizer_updates", "train_shards", "bank_sha256", "revision",
                      "batch_sha256", "batch_split_sha256", "practice_replay_ids", "train"):
            with self.assertRaises(ValueError):
                bind(dict(info, **{field: None}))
        items[2]["answer"] = "33"
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            bind(info)
