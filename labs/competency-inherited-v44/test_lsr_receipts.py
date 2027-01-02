from lsr_receipts import verify
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import unittest

from lsr_pairs import controls, digest
import lsr_resume as lr


def raw(obj):
    return json.dumps(obj, sort_keys=True).encode()


def pin(data):
    return hashlib.sha256(data).hexdigest()


class Receipts(unittest.TestCase):
    def setUp(self):
        self.x = controls([], 300, 613)
        self.spec = lr.plan(self.x, ordered=digest(self.x), report="a"*64, weights="b"*64,
                            config="c"*64, revision="d"*40, method="e"*64)
        self.blocks = []
        self.rows = []
        for i in range(3):
            self.step(i)

    def step(self, i):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=i)
        score = dict(total=20, baseline=12, candidate=11, exact_before=11,
                     exact_after=10, gains=3, regressions=4)
        self.state = lr.advance(self.x, self.spec, self.rows, lambda _: score, self.rows.append)
        meta = dict(admission=dict(attempts=1, wait_seconds=0), batch_size=4,
                    started=start.isoformat(), finished=(start+timedelta(seconds=30)).isoformat(),
                    generation_seconds=dict(baseline=4, candidate=5), seconds=30.5,
                    peak_bytes=12345, load_seconds=7, plan_sha256="1"*64)
        self.blocks.append(dict(meta=meta, record=self.rows[-1]))

    def legacy(self, blocks):
        if pin(raw(blocks[0])) != pin(raw(self.blocks[0])):
            raise ValueError
        for b in blocks:
            if b["meta"]["plan_sha256"] != "1"*64 or b["meta"]["batch_size"] != 4:
                raise ValueError
        return lr.inspect(self.x, self.spec, [b["record"] for b in blocks], anchor=self.state["tip"])

    def test_control(self):
        self.assertEqual(self.legacy(self.blocks), self.state)
        self.assertIsNone(self.state["score"])

    def test_unbound(self):
        for i in (1, 2):
            for field in ("peak_bytes", "seconds", "load_seconds", "baseline", "candidate"):
                with self.subTest(block=i, field=field):
                    blocks = copy.deepcopy(self.blocks)
                    meta = blocks[i]["meta"]
                    (meta if field in meta else meta["generation_seconds"])[field] += 1
                    self.assertEqual(self.legacy(blocks), self.state)
                    with self.assertRaises(ValueError):
                        self.check(list(map(raw, blocks)))

    def check(self, data, pins=None):
        if pins is None:
            pins = [pin(raw(b)) for b in self.blocks]
        return verify(self.x, self.spec, data, pins=pins, anchor=self.state["tip"],
                      plan_hash="1"*64, batch=4)

    def test_partial_and_complete(self):
        self.assertEqual(self.check(list(map(raw, self.blocks))), self.state)
        for i in range(3, 30):
            self.step(i)
        self.assertEqual(self.check(list(map(raw, self.blocks)))["score"]["total"], 600)

    def test_incomplete_or_reordered(self):
        a,b,c = map(raw, self.blocks)
        for data in ([a,b], [a,c,b], [a,a,c], [], [a,b,c,c], [a,b,c+b" "]):
            with self.assertRaises(ValueError):
                self.check(data)
        with self.assertRaises(ValueError):
            self.check([a,b], [pin(a),pin(b)])

    def test_bad_metadata_even_if_pinned(self):
        bad = [
            {"started": self.blocks[0]["meta"]["started"]},
            {"finished": self.blocks[1]["meta"]["started"]},
            {"started": "2026-01-01T00:01:00"},
            {"peak_bytes": True}, {"batch_size": 4.0}, {"admission": {}},
            {"seconds": 20}, {"seconds": float("inf")}, {"load_seconds": float("nan")},
            {"generation_seconds": {"baseline": -1, "candidate": 3}},
            {"generation_seconds": {"baseline": 20, "candidate": 30}},
            {"plan_sha256": "2"*64}, {"unknown": 1}
        ]
        for change in bad:
            with self.subTest(change=change), self.assertRaises(ValueError):
                blocks = copy.deepcopy(self.blocks)
                blocks[1]["meta"].update(change)
                data = list(map(raw, blocks))
                self.check(data, list(map(pin, data)))

    def test_duplicate_keys(self):
        data = list(map(raw, self.blocks))
        data[1] = data[1].replace(b'"seconds":', b'"seconds":1,"seconds":')
        with self.assertRaises(ValueError):
            self.check(data, list(map(pin, data)))

    def test_chain_even_if_pinned(self):
        self.blocks[2]["record"]["score"]["baseline"] -= 1
        with self.assertRaises(ValueError):
            self.check(list(map(raw, self.blocks)))
