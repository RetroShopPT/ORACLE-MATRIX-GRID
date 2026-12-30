"""Offline selector integration. Synthetic upstream receipts, no model or gate."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import prepare_multigeneration as prep
from test_freeze_carry import first, project, question, signature, swapped


def exercise(projector=project, size=1, legacy=False, seed=3):
    previous_cases = [(1, i, 50) for i in range(20)]
    prior = [question(*c) for c in previous_cases]
    prior_hash = prep.digest(prior)
    incoming = question(0, *swapped(*first(seed)))
    bank = [question(0, i, i) for i in range(size)]
    if not legacy:
        bank[0] = incoming
    empty = dict(train=[], validation=[], test=[])

    def batch(generation, shard, domain):
        return None, dict(empty, train=bank[shard::300])

    # The fixture checks selection and reuses synthetic answers. It does
    # not attest real provenance or stand in for the independent C check.
    api = SimpleNamespace(REV="fixture", cur=SimpleNamespace(batch=batch),
                          verified_batch=lambda *_: empty,
                          make_holdout=lambda *a, **k: ([], []),
                          operand_key=projector, sample=lambda _: (prior, previous_cases),
                          reference=lambda cases: [question(*c)["answer"] for c in cases])
    modules = {"independent_eval44": api, "verify_trace44": SimpleNamespace(question=question)}
    line = dict(chain=[dict(run="fixture", report_sha256="fixture")])
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        lab = root / "oracle-fusion" / "evolution-lab"
        lab.mkdir(parents=True)
        for domain in ("m68k", "arm64"):
            prep.save(lab / (domain + "-practice.json"), dict(practice_only=True, rows=[]))
        # A stable parent name keeps the synthetic evaluation manifest reproducible.
        history = lab / "prior.json"
        prep.save(history, dict(admitted=False, scope="evaluation_only", novel=[],
                               novel_sha256=prep.digest([]), regression=prior,
                               regression_sha256=prior_hash, previous_holdout_sha256=prior_hash))
        results = lab.parent / "fusion20-eval44"
        results.mkdir()
        prep.save(results / "result.json", dict(holdout_sha256=prior_hash))
        if legacy:
            folder = root / "olie-specialist-c68k-arm64-v1" / "curriculum42"
            folder.mkdir(parents=True)
            # Each bank row must occupy one line.
            (folder / "bank-fixture.jsonl").write_text(json.dumps(dict(incoming, domain="m68k")))
        with (patch.dict(sys.modules, modules),
              patch.object(prep, "lineage_for_evaluate", return_value=line),
              patch.object(prep, "verified_exclusions", return_value=([], set())),
              patch.object(prep, "read_pinned_report", return_value={"curriculum_generation": 1})):
            prep.prepare(root, root, "fixture", "fixture", seed, [1, 2], history)
        return prep.read(root / "evaluation-only.json")


class PrepareCarryTests(unittest.TestCase):
    def test_generated_and_legacy_banks(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                result = exercise(legacy=legacy)
                self.assertFalse(result["admitted"] or result["training"] or result["promoted"])
                self.assertEqual(len(result["novel"]), 20)
                self.assertEqual(result["full_v44_novel_projected_hits"], 0)
                for op, x, y in result["novel_cases"]:
                    if op == 0:
                        self.assertNotEqual(signature(x, y), signature(*first(3)))

    def test_single_projection_and_unknown_bank(self):
        target = question(0, *swapped(*first(3)))["prompt"]
        seen = []

        def counted(row):
            if row["prompt"] == target:
                seen.append(1)
            return project(row)

        exercise(counted, size=1024)
        self.assertEqual(len(seen), 1)
        with self.assertRaisesRegex(ValueError, "unrecognized generated"):
            exercise(lambda row: None if row["prompt"] == target else project(row))
