"""Exercise pre-existing corruption and preserve post-publication recovery rules."""
from contextlib import nullcontext
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from checkpoint_pins import AggregateAnchor, recover_pinned, capture_pin
from resumable_overlap import digest, encode, decode
from resume_directory import MANIFEST
from test_overlap_journal import fixture
from test_resume_directory import write_case
import preflight_append_pin as candidate
import verified_append_pin as baseline

INVALID_CASES = ("manifest_bytes", "first_receipt_bytes", "last_receipt_bytes",
                 "same_name_directory", "foreign_entry", "missing_receipt",
                 "authority_changed")


def inventory(root):
    return {p.relative_to(root).as_posix():
            ("file", digest(p.read_bytes())) if p.is_file() else ("directory", None)
            for p in root.rglob("*")}


def prepare(root):
    snap, receipts, _ = fixture()
    j, a = root / "j", root / "a"
    j.mkdir()
    a.mkdir()
    kw = dict(run_sha256="1"*64,
              manifest_sha256=write_case(j, snap, receipts[:2])["manifest_sha256"],
              anchor=AggregateAnchor(2, digest(receipts[1]), "a"*64))
    p = recover_pinned(snap, j, a, **kw)
    summary = p.verifier.append(receipts[2], digest(receipts[2]))
    kwargs = dict(kw, previous_receipts=tuple(receipts[:2]),
                  receipt=receipts[2], incremental_summary=summary)
    return snap, receipts, j, a, kw, kwargs


def corrupt(j, case):
    if case == "manifest_bytes":
        path = j / MANIFEST
    elif case == "first_receipt_bytes":
        path = j / "chunk-0001.json"
    elif case == "last_receipt_bytes":
        path = j / "chunk-0002.json"
    elif case == "same_name_directory":
        path = j / "chunk-0001.json"
        path.unlink()
        path.mkdir()
        return
    elif case == "foreign_entry":
        (j / "extra").write_bytes(b"synthetic")
        return
    elif case == "missing_receipt":
        (j / "chunk-0001.json").unlink()
        return
    elif case == "authority_changed":
        return
    else:
        raise AssertionError(case)
    # Same size and filename; hash rather than length detects the damage.
    raw = path.read_bytes()
    path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])


def authority_race(module):
    original = module._load_authority
    calls = 0

    def change(*args, **kwargs):
        nonlocal calls
        calls += 1
        value = original(*args, **kwargs)
        return value if calls == 1 else (value[0], value[1], "b"*64)
    return patch.object(module, "_load_authority", change)


def attempt(module, case, root):
    snap, rs, j, a, kw, kwargs = prepare(root)
    corrupt(j, case)
    before = inventory(root)
    context = authority_race(module) if case == "authority_changed" else nullcontext()
    error = None
    with context:
        try:
            module.append_and_capture(snap, j, a, **kwargs)
        except (ValueError, OSError) as exc:
            error = type(exc).__name__
    after = inventory(root)
    return dict(rejected=error is not None, unchanged=before == after,
                orphan=(j/"chunk-0003.json").exists(), pin=(a/"pin-0003.json").exists(),
                original_preserved=all(after.get(k) == v for k,v in before.items()))


class PreflightTests(unittest.TestCase):
    def test_preexisting_invalid_prefix_never_creates_suffix(self):
        for case in INVALID_CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                result = attempt(candidate, case, Path(tmp))
                self.assertEqual(result, dict(rejected=True, unchanged=True,
                    orphan=False, pin=False, original_preserved=True))

    def test_valid_same_pin_and_restart(self):
        results = []
        for module in (baseline, candidate):
            with tempfile.TemporaryDirectory() as tmp:
                snap, rs, j, a, kw, kwargs = prepare(Path(tmp))
                summary, pin = module.append_and_capture(snap,j,a,**kwargs)
                restored = recover_pinned(snap,j,a,**kw)
                self.assertEqual(restored.summary(), summary)
                results.append((summary, pin, restored.tip, inventory(Path(tmp))))
        self.assertEqual(*results)

    def test_postpublication_mutation_still_blocks_pin_and_preserves_orphan(self):
        for module in (baseline, candidate):
            with self.subTest(module=module.__name__), tempfile.TemporaryDirectory() as tmp:
                snap, rs, j, a, kw, kwargs = prepare(Path(tmp))
                original = module.publish_json_once
                def mutate(path, *args, **kw):
                    result = original(path, *args, **kw)
                    if path.name.startswith("chunk-"):
                        corrupt(j, "first_receipt_bytes")
                    return result
                with patch.object(module, "publish_json_once", mutate):
                    with self.assertRaises((ValueError, OSError)):
                        module.append_and_capture(snap,j,a,**kwargs)
                self.assertEqual((j/"chunk-0003.json").read_bytes(), rs[2])
                self.assertFalse((a/"pin-0003.json").exists())
                with self.assertRaises(ValueError):
                    recover_pinned(snap,j,a,**kw)

    def test_valid_publication_interrupt_remains_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap, rs, j, a, kw, kwargs = prepare(Path(tmp))
            original = candidate.publish_json_once
            def pause(path, *args, **kw):
                if path.name.startswith("pin-"):
                    raise RuntimeError("pause")
                return original(path,*args,**kw)
            with patch.object(candidate, "publish_json_once", pause):
                with self.assertRaisesRegex(RuntimeError, "pause"):
                    candidate.append_and_capture(snap,j,a,**kwargs)
            self.assertEqual((j/"chunk-0003.json").read_bytes(),rs[2])
            self.assertFalse((a/"pin-0003.json").exists())
            with self.assertRaises(ValueError):
                recover_pinned(snap,j,a,**kw)


if __name__ == "__main__":
    unittest.main()
