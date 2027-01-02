from copy import deepcopy
from hashlib import sha256
import json
import unittest

from arm64_group_holdout import compare, digest, verified_batch
from arm64_history_window import extend_history
from test_arm64_ubfiz import row, witness


def encode(record):
    return json.dumps(record, sort_keys=True).encode()


class Window(unittest.TestCase):
    def setUp(self):
        self.blocks = {}
        self.records = []
        self.rows = []
        for shard in (0, 1):
            block = [dict(row(i+100*shard, 2, 9,
                              "train" if i < 80 else "validation" if i < 90 else "test"),
                          id=f"v42-1-{100*shard+i}") for i in range(100)]
            self.rows.extend(block)
            self.blocks[1, shard] = block
            parts = dict(train=block[:80], validation=block[80:90], test=block[90:])
            report = dict(domain="arm64", evaluation_scope="v42_project_traces",
                          curriculum_generation=1, continuous_shard=shard, train_shards=[shard],
                          revision="r", train=80, train_presentations=80, optimizer_updates=40,
                          practice_replay_ids=[], bank_sha256="bank", batch_sha256=digest(parts),
                          batch_split_sha256={k: digest(sorted(r["id"] for r in v))
                                              for k, v in parts.items()})
            verified_batch(report, block, "bank", "r")
            self.records.append((shard+1, encode(report)))
        self.batch = parts
        self.previous = dict(status="verified_diagnostic_only", seed=3,
                             history_window=dict(first=2, last=2, missing=[],
                                                 matched=[[2, sha256(encode(report)).hexdigest()]]),
                             paired=compare(self.rows, [parts], [], 3, witness))

    def extend(self, records):
        return extend_history(iter(records), 1, self.previous, self.blocks, {1: "bank"},
                              "r", [], witness)

    def test_one_shot(self):
        got = compare(iter(self.rows), [{k: iter(v) for k, v in self.batch.items()}],
                      [], 3, witness)
        self.assertEqual(self.previous["paired"], got)
        self.assertEqual(got["baseline"]["exclusive_test_in_observed_evaluation"], 10)

    def test_expanded_same_groups(self):
        frozen = deepcopy(self.previous)
        d = self.extend(self.records)
        self.assertEqual(self.previous, frozen)
        self.assertEqual(d["scanned"], 2)
        self.assertEqual(d["previous_reports"], 1)
        self.assertEqual(d["distinct_batches"], 2)
        self.assertEqual(d["paired"]["baseline"]["exclusive_test_in_observed_evaluation"], 20)
        self.assertEqual(d["paired"]["candidate"]["test_in_observed_evaluation"], 0)
        self.assertEqual(d["paired"]["candidate"]["split_sha256"],
                         frozen["paired"]["candidate"]["split_sha256"])
        self.assertFalse(any(d[k] for k in ("lineage_verified", "evaluation_admitted",
                                            "model_evaluated", "training")))
        for key in ("prompt", "answer", "W0=", "v42-1-"):
            self.assertNotIn(key, json.dumps(d))

    def test_duplicate_vs_repeated_batch(self):
        raw = self.records[1][1]
        for copy in (raw, raw + b" ", json.dumps(json.loads(raw), indent=2).encode()):
            with self.assertRaisesRegex(ValueError, "duplicate report"):
                self.extend([(1, copy), (2, raw)])
        repeated = encode(dict(json.loads(raw), observed_at="earlier"))
        d = self.extend([(1, repeated), (2, raw)])
        self.assertEqual((d["distinct_batches"], d["repeated_batches"]), (1, 1))
        self.assertEqual(d["paired"]["observed_groups"], self.previous["paired"]["observed_groups"])

    def test_missing_extra_or_reordered(self):
        a, b = self.records
        for seq in ([a], [b], [b, a], [a, a], [a, b, (3, b[1])], [(True, a[1]), b]):
            with self.assertRaises(ValueError):
                self.extend(seq)

    def test_scope_and_integrity(self):
        a, b = self.records
        self.assertEqual(self.extend([(1, encode(dict(domain="c", evaluation_scope="other"))),
                                     b])["paired"]["reports"], 1)
        for raw in (b'{}', b'{"domain":"arm64","domain":"c","evaluation_scope":"other"}',
                    b'{"domain":"c","evaluation_scope":NaN}', b''):
            with self.assertRaises(ValueError):
                self.extend([(1, raw), b])
        for key, value in (("domain", "arm64 "), ("evaluation_scope", "v42_project_traces "),
                           ("revision", "other"), ("train", 80.0), ("train_shards", [False]),
                           ("curriculum_generation", True), ("continuous_shard", 1),
                           ("bank_sha256", "wrong"), ("batch_sha256", "wrong")):
            with self.assertRaises(ValueError):
                self.extend([(1, encode(dict(json.loads(a[1]), **{key: value}))), b])

    def test_conflicting_batch_classification(self):
        a, b = self.records
        for changes in (dict(domain="c"), dict(evaluation_scope="other"),
                        dict(domain="m68k", evaluation_scope="v44_m68k")):
            with self.subTest(changes=changes):
                raw = encode(dict(json.loads(a[1]), **changes))
                with self.assertRaisesRegex(ValueError, "batch classification conflict at run 1"):
                    self.extend([(1, raw), b])

    def test_skipped_fingerprint(self):
        a, b = self.records
        item = json.loads(a[1])
        for batch in (item["batch_sha256"].upper(), {}, True, "bad"):
            raw = encode(dict(item, domain="c", batch_sha256=batch))
            with self.assertRaisesRegex(ValueError, "at run 1"):
                self.extend([(1, raw), b])

    def test_foreign_batch_same_shard(self):
        a, b = self.records
        # The same bank, generation or shard alone does not identify a batch.
        for change in (dict(domain="c"), dict(evaluation_scope="other")):
            raw = encode(dict(json.loads(a[1]), **change, batch_sha256=digest(["other"]),
                              batch_split_sha256={}))
            d = self.extend([(1, raw), b])
            self.assertEqual(d["paired"], self.previous["paired"])
            self.assertEqual(d["scanned"], 2)

    def test_conflict_with_bound_block(self):
        _, b = self.records
        hidden = encode(dict(json.loads(b[1]), domain="c"))
        with self.assertRaisesRegex(ValueError, "batch classification conflict at run 1"):
            self.extend([(1, hidden), b])

    def test_earliest_conflict_across_blocks(self):
        a, b = self.records
        self.previous["history_window"].update(first=4, last=4,
            matched=[[4, sha256(b[1]).hexdigest()]])
        hidden = encode(dict(json.loads(a[1]), domain="c"))
        other = encode(dict(json.loads(b[1]), domain="m68k"))
        repeated = encode(dict(json.loads(hidden), observed_at="later"))
        with self.assertRaisesRegex(ValueError, "batch classification conflict at run 1"):
            self.extend([(1, hidden), (2, other), (3, repeated), (4, b[1])])

    def test_cross_domain_pairs(self):
        a, b = self.records
        for source in (a, b):
            for domain in ("cpp", "verilog", "swift", "python"):
                for scope in ("v42_project_traces", "v45_translate", "synthetic"):
                    item = dict(json.loads(source[1]), domain=domain, evaluation_scope=scope)
                    with self.subTest(block=source[0], domain=domain, scope=scope):
                        foreign = dict(item, batch_sha256=digest([source[0], domain, scope]),
                                       batch_split_sha256={})
                        result = self.extend([(1, encode(foreign)), b])
                        self.assertEqual(result["paired"], self.previous["paired"])
                        with self.assertRaisesRegex(ValueError, "batch classification conflict at run 1"):
                            self.extend([(1, encode(item)), b])

    def test_conflict_after_unrelated_report(self):
        a, b = self.records
        self.previous["history_window"].update(first=3, last=3,
            matched=[[3, sha256(b[1]).hexdigest()]])
        other = encode(dict(domain="c", evaluation_scope="other", batch_sha256=digest([])))
        hidden = encode(dict(json.loads(a[1]), domain="c"))
        with self.assertRaisesRegex(ValueError, "batch classification conflict at run 2"):
            self.extend([(1, other), (2, hidden), (3, b[1])])

    def test_changed_anchor(self):
        a, b = self.records
        with self.assertRaisesRegex(ValueError, "changed window"):
            self.extend([a, (2, b[1] + b" ")])
        self.previous["paired"]["candidate"]["split_sha256"]["test"] = "changed"
        with self.assertRaisesRegex(ValueError, "reference mismatch"):
            self.extend(self.records)

    def test_wrong_block(self):
        self.blocks[1, 0].reverse()
        with self.assertRaisesRegex(ValueError, "offsets"):
            self.extend(self.records)


def synthetic_window(*, foreign_hashes=False):
    """Two artificial banks. No project data or model calls."""
    blocks, rows, recent, matched = {}, [], [], []
    pins = {1: "bank-a", 2: "bank-b"}
    targets = {}
    for i in range(200):
        gen, shard = divmod(i, 100)
        gen += 1
        block = []
        for j in range(100):
            split = "train" if j < 80 else "validation" if j < 90 else "test"
            item = dict(domain="arm64", family="unprojected", split=split)
            if j < 4:
                item = row(5*i + j, 4, 12)
            if j == (90 if i % 2 else 80):
                # Every fourth test item recycles its own block's first train group.
                item = row(5*i + (4096 if i % 8 == 1 else 4), 4, 12, split)
            item["id"] = f"v42-{gen}-{100*shard+j}"
            block.append(item)
            if item["family"] == "arm64_native":
                rows.append(item)
        blocks[gen, shard] = block
        parts = dict(train=block[:80], validation=block[80:90], test=block[90:])
        # Place exactly ten targets in the final 300 positions.
        run = 1 + i * 25 if i < 190 else 4911 + (i-190) * 30
        report = dict(domain="arm64", evaluation_scope="v42_project_traces",
                      curriculum_generation=gen, continuous_shard=shard, train_shards=[shard],
                      revision="r", train=80, train_presentations=80, optimizer_updates=40,
                      practice_replay_ids=[], bank_sha256=pins[gen], batch_sha256=digest(parts),
                      batch_split_sha256={k: digest(sorted(r["id"] for r in v))
                                          for k, v in parts.items()})
        raw = targets[run] = encode(report)
        if run >= 4911:
            recent.append(verified_batch(report, block, pins[gen], "r"))
            matched.append([run, sha256(raw).hexdigest()])
    previous = dict(status="verified_diagnostic_only", seed=3,
                    history_window=dict(first=4911, last=5210, missing=[], matched=matched),
                    paired=compare(rows, recent, [], 3, witness))

    def records():
        for run in range(1, 5211):
            if run in targets:
                yield run, targets[run]
            else:
                item = dict(domain="c", evaluation_scope="other", index=run)
                if foreign_hashes:
                    item["batch_sha256"] = digest(["foreign", run])
                yield run, encode(item)

    return previous["paired"], extend_history(records(), 1, previous, blocks, pins, "r", [], witness)


class FullWindow(unittest.TestCase):
    def test_foreign_hashes_preserve_comparison(self):
        _, result = synthetic_window(foreign_hashes=True)
        self.assertEqual(result["scanned"], 5210)
        self.assertEqual(result["distinct_batches"], 200)
        self.assertEqual(result["paired"], synthetic_window()[1]["paired"])

    def test_synthetic_window(self):
        old, result = synthetic_window()
        full = result["paired"]
        self.assertEqual((result["scanned"], result["distinct_batches"]), (5210, 200))
        self.assertEqual(old["observed_groups"], dict(train=40, validation=5, test=5))
        self.assertEqual(full["observed_groups"], dict(train=800, validation=100, test=100))
        self.assertEqual(full["baseline"]["test_in_observed_training"], 25)
        self.assertEqual(full["baseline"]["exclusive_test_in_observed_evaluation"], 75)
        self.assertEqual(full["candidate"]["evaluation_in_blocked"], 0)
        self.assertEqual(full["candidate"]["split_sha256"], old["candidate"]["split_sha256"])
