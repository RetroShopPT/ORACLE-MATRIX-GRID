"""Public synthetic SQLite restore witness. Never opens a real checkpoint."""
import json
from pathlib import Path
import tempfile
import unittest

from probe_checkpoint import ProbeCheckpoint
from test_gpu_residency import COLD, FULL
from test_residency_contract import IDENT, Wire
from test_resumable_probe import Pause, pause_after
from test_terminal_evidence import run

# Earlier field values are obscured by json.loads' default last-key-wins.
# Both contradictory and identical duplicates are invalid evidence.
DUPLICATES = (
    ('"id"', '"other"'),
    ('"domain"', '"other"'),
    ('"completed"', 'false'),
    ('"correct"', 'false'),
    ('"diagnostic"', '"wrong_integer"'),
    ('"finish"', '"length"'),
    ('"total_ms"', '-1'),
    ('"ttft_ms"', '-1'),
    ('"resident_before"', '"resident"'),
    ('"resident_after"', '"cold"'),
    ('"resident_vram_bytes"', '0'),
    (r'"\u0063orrect"', 'true'),  # same decoded key and same value
    ('"correct"', '"synthetic-marker"'),
    ('"correct"', 'NaN'),
)

def witness(duplicate=None, *, reformat=False, as_blob=False):
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"probe.db"
        wire=Wire()
        try:
            run(path,wire,[COLD,FULL],guard=pause_after(1))
        except Pause:
            pass
        else:
            raise AssertionError("fixture failed to interrupt")
        with ProbeCheckpoint(path,IDENT) as cp:
            raw=cp.db.execute("SELECT row_json FROM cases WHERE ordinal=0").fetchone()[0]
            if duplicate:
                key,value=duplicate
                assert json.loads(key) in json.loads(raw),key
                raw="{"+key+":"+value+","+raw[1:]
            elif reformat:
                raw=json.dumps(json.loads(raw),indent=2)
            stored=raw.encode("utf-8") if as_blob else raw
            with cp.db:
                cp.db.execute("UPDATE cases SET row_json=? WHERE ordinal=0",(stored,))
        try:
            report=run(path,wire,[COLD]+[FULL]*45)
        except ValueError as exc:
            with ProbeCheckpoint(path,IDENT) as cp:
                saved=cp.db.execute("SELECT row_json FROM cases WHERE ordinal=0").fetchone()[0]
                count=cp.db.execute("SELECT count(*) FROM cases").fetchone()[0]
            return dict(rejected=True,calls=len(wire.calls),rows=count,unchanged=saved==stored,
                        redacted="synthetic-marker" not in str(exc))
        with ProbeCheckpoint(path,IDENT) as cp:
            count=cp.db.execute("SELECT count(*) FROM cases").fetchone()[0]
        return dict(rejected=False,calls=len(wire.calls),rows=count,correct=report["correct"],
                    sessions=report["sessions"],timing=report["timing_comparable"])

class CheckpointJSONShapeTests(unittest.TestCase):
    def test_duplicates_fail_before_any_new_dispatch(self):
        for duplicate in DUPLICATES:
            with self.subTest(field=duplicate[0],value=duplicate[1]):
                self.assertEqual(witness(duplicate),dict(rejected=True,calls=1,rows=1,
                                                       unchanged=True,redacted=True))

    def test_duplicate_blob_rejected(self):
        self.assertEqual(witness(DUPLICATES[0],as_blob=True),dict(rejected=True,calls=1,rows=1,
                                                               unchanged=True,redacted=True))

    def test_valid_rows_preserve_resume_and_legacy_formatting(self):
        for reformat,as_blob in ((False,False),(True,False),(False,True)):
            with self.subTest(reformat=reformat,as_blob=as_blob):
                self.assertEqual(witness(reformat=reformat,as_blob=as_blob),dict(rejected=False,calls=24,rows=24,
                                                               correct=24,sessions=2,timing=False))

if __name__=="__main__":
    unittest.main()
