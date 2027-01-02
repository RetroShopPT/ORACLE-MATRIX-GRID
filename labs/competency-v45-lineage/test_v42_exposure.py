import json
from pathlib import Path
import tempfile
import unittest

import v42_exposure as v


def row(f, q, answer):
    return dict(domain="arm64", family=f, prompt="ARM64: "+q, answer=str(answer))


def ring(x, y, size=8):
    return row("ring", f"Ring capacity {size}, one empty slot. Read index={x} modulo capacity, write index={y} modulo capacity. Free slots?", (x-y-1)%size)


def native(x, n):
    return row("arm64_native", f"W0={x}. UBFIZ W1,W0,#{n},#8. Unsigned W1?", (x & 255) << n)


class Inputs(unittest.TestCase):
    def test_invariance(self):
        for n in range(1, 13):
            for x in range(256):
                self.assertEqual(v.key(native(x,n)), v.key(native(0xffffff00+x,n)))
        for x in range(8):
            for y in range(8):
                self.assertEqual(v.key(ring(x,y)), v.key(ring(x+8,y+24)))

    def test_controls(self):
        self.assertNotEqual(v.key(ring(1,2)), v.key(ring(2,3)))
        self.assertNotEqual(v.key(native(2,1)), v.key(native(1,2)))
        self.assertNotEqual(v.key(ring(0,7)), v.key(native(0,1)))
        self.assertEqual(v.compare([native(1,2), native(257,2)], [native(513,2)])["effective"],1)

    def test_other_families(self):
        for f, q, answer in [
            ("field", "Extract bits 5..2 inclusive of 60 (LSB=0).",15),
            ("endian", "Store 65537 as big endian uint32. Read bytes 2,3 as little endian uint16 (zero based).",256),
            ("carry", "Add low 16 bits of 65534 and 1 with carry-in 1. Return carry-out.",1),
            ("rotate", "Rotate low 16 bits of 32769 left 1 within 16 bits.",3),
            ("merge", "Replace bits 4..1 of 63 with low nibble of 16 (LSB=0).",33),
            ("branch", "PC after fetch=0. Add signed 8-bit displacement encoded by low byte of 255. Wrap to 24 bits.",16777215),
            ("clock", "NEO68K clock: 10 internal cycles at x4, 3 fixed bus ticks. Each base cycle or tick costs 4 units. Scale internal only. Total units?",22),
            ("pipeline", "For r=131078, repeat 2 times: r=((r>>1) XOR 1) AND 65535. Final r?",0),
            ("repair", "Fix uint32 alignment bug: (9+7) & 7 should round 9 UP to multiple of 8. Return corrected result.",16)
        ]:
            self.assertEqual(v.key(row(f,q,answer))[0],f)
            with self.assertRaises(ValueError):
                v.key(row(f,q,answer+1))

    def test_reject(self):
        for r in [ring(1,2,7),native(1,13),dict(native(1,1),prompt="bad"),dict(native(1,1),domain="c")]:
            with self.assertRaises(ValueError):
                v.key(r)


class Chain(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        rows = [dict(native(i,1),id=f"v42-2-{i}",split="train" if i%100<80 else "validation" if i%100<90 else "test") for i in range(200)]
        self.bank = self.root/"bank"
        self.bank.write_bytes(b"".join(json.dumps(r).encode()+b"\n" for r in rows)+b"{}\n"*59800)
        self.fp = v.sha(self.bank.read_bytes())
        parent = None
        for s in range(2):
            name = f"continuous-{s:06}"
            folder = self.root/name/"adapter"
            folder.mkdir(parents=True)
            artifacts = {}
            for file in ("adapter_model.safetensors","adapter_config.json"):
                (folder/file).write_bytes(bytes([s]))
                artifacts[file] = v.sha(bytes([s]))
            b = {k:[r for r in rows[s*100:s*100+100] if r["split"]==k] for k in v.SPLITS}
            lin = dict(schema=1, mode="inherited" if s else "fresh", parent=parent, artifacts=artifacts)
            self.report = dict(lineage=lin,prior_experimental=bool(s),curriculum_generation=2,
                continuous_shard=s,train_shards=[s],train=80,train_presentations=80,epochs=1,
                practice_replay_ids=[],batch_sha256=v.digest(b),bank_sha256=self.fp,
                batch_split_sha256={k:v.digest(sorted(r["id"] for r in group)) for k,group in b.items()},
                domain="arm64",evaluation_scope="v42_project_traces",revision="r",model="m",
                accepted_experimental=True,promoted=False,adapter_saved=True)
            self.path = folder.parent/"report.json"
            self.path.write_text(json.dumps(self.report))
            parent = dict(run=name,report_sha256=v.sha(self.path.read_bytes()),artifacts=artifacts)

    def run_audit(self):
        self.path.write_text(json.dumps(self.report))
        return v.audit(self.root,self.bank,self.fp,"continuous-000001",v.sha(self.path.read_bytes()),"r")

    def test_replay(self):
        self.assertEqual(self.run_audit()["labels_checked"],200)

    def test_artifact(self):
        (self.root/"continuous-000000/adapter/adapter_config.json").write_text("changed")
        with self.assertRaisesRegex(ValueError,"adapter"):
            self.run_audit()

    def test_splits(self):
        self.report["batch_split_sha256"]["train"] = "invalid"
        with self.assertRaisesRegex(ValueError,"fingerprint"):
            self.run_audit()

    def test_missing_ancestor(self):
        self.report["lineage"]["parent"]["artifacts"] = None
        with self.assertRaisesRegex(ValueError,"bad link"):
            self.run_audit()

    def test_unknown(self):
        self.report.pop("lineage")
        with self.assertRaisesRegex(ValueError,"ancestry"):
            self.run_audit()

    def test_bank(self):
        self.bank.write_bytes(b"x")
        with self.assertRaisesRegex(ValueError,"bank mismatch"):
            self.run_audit()

    def test_scope(self):
        self.report["evaluation_scope"] = "v45_translate"
        with self.assertRaisesRegex(ValueError,"scope"):
            self.run_audit()
