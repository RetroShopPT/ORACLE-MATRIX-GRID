import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from compare_reports import compare

class Pause(RuntimeError): pass
class MockOllama:
    def __init__(self, rows):
        self.by_prompt={r["prompt"]:r["expected"] for r in rows}
        self.calls=[]
    def open(self, request, timeout):
        data=json.loads(request.data)
        prompt=data["messages"][0]["content"]
        self.calls.append(prompt)
        answer=self.by_prompt[prompt]
        return Response([json.dumps({"message":{"content":answer}}).encode(),
                        b'{"done":true,"done_reason":"stop","eval_count":1,"eval_duration":1000000}'])

class Response(list):
    def __enter__(self):return self
    def __exit__(self,*args):return False

def pause_after(n):
    count=0
    def guard():
        nonlocal count
        if count==n:raise Pause("lease lost")
        count+=1
    return guard

class BaselineTest(unittest.TestCase):
    def test_interruption_baseline(self):
        mock=MockOllama(probe.cases(103))
        with patch.object(probe.urllib.request,"build_opener",return_value=mock):
            with self.assertRaises(Pause):
                probe.run("http://127.0.0.1:12345","test","ollama",103,pause_after(7))
            result=probe.run("http://127.0.0.1:12345","test","ollama",103)
        self.assertEqual(len(mock.calls),31)
        self.assertEqual(len(set(mock.calls)),24)
        self.assertEqual(result["correct"],24)

class CheckpointTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.sqlite3"
        self.identity=dict(node="test-node", engine_revision="mock-v1",
            model_revision="a"*64, device="mock", execution_config="fixed")
        self.mock=MockOllama(probe.cases(103))
        self.patch=patch.object(probe.urllib.request,"build_opener",return_value=self.mock)
        self.patch.start()
    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()
    def run_probe(self, guard=lambda:None, seed=103, identity=None):
        with ProbeCheckpoint(self.path, identity or self.identity) as cp:
            return probe.run("http://127.0.0.1:12345","test","ollama",seed,guard,checkpoint=cp)
    def test_interruption_resumes_without_duplicate_requests(self):
        with self.assertRaises(Pause):self.run_probe(pause_after(7))
        self.assertEqual(len(self.mock.calls),7)
        report=self.run_probe()
        self.assertEqual(len(self.mock.calls),24)
        self.assertEqual(len(set(self.mock.calls)),24)
        self.assertEqual((report["correct"],report["complete"],report["total"]),(24,24,24))
        self.assertEqual(report["suite_sha256"],probe.fingerprint(probe.cases(103)))
        self.assertEqual(report["sessions"],2)
        self.assertFalse(report["timing_comparable"])
        self.assertEqual(report["total_samples"],0)
        self.assertEqual(report["ttft_samples"],0)
        self.assertIsNone(report["total_p50_ms"])
        self.assertTrue(all(r["total_ms"] is None and r["ttft_ms"] is None for r in report["rows"]))
        before=dict(report,rows=[dict(r,total_ms=2,ttft_ms=1) for r in report["rows"]])
        attrs=dict(node="test-node",backend="ollama",threads=2,context=1024,device="mock")
        paired=compare(dict(before,**attrs),dict(report,**attrs),
                       expected_suite_sha256=probe.fingerprint(probe.cases(103)))
        self.assertEqual(paired["paired_total"]["pairs"],0)
        self.assertEqual(paired["paired_ttft"]["pairs"],0)
        self.assertEqual(paired["cases"],24)
        self.assertEqual(self.run_probe(),report)
        self.assertEqual(len(self.mock.calls),24)
        with ProbeCheckpoint(self.path,self.identity) as cp:
            raw=cp.db.execute("SELECT row_json FROM cases").fetchall()
            self.assertTrue(all("answer" not in json.loads(x[0]) and "prompt" not in json.loads(x[0]) for x in raw))
            self.assertEqual(len(raw),24)
    def test_requires_explicit_guard(self):
        with ProbeCheckpoint(self.path,self.identity) as cp:
            with self.assertRaises(ValueError):
                probe.run("http://127.0.0.1:12345","test","ollama",103,checkpoint=cp)
        self.assertEqual(len(self.mock.calls),0)
    def test_uninterrupted_preserves_metrics(self):
        report=self.run_probe()
        self.assertTrue(report["timing_comparable"])
        self.assertEqual(report["sessions"],1)
        self.assertEqual(report["total_samples"],24)
        self.assertEqual(report["ttft_samples"],24)
    def test_mismatch_refused_before_any_new_call(self):
        with self.assertRaises(Pause):self.run_probe(pause_after(7))
        for kw in (dict(seed=104),dict(identity=dict(self.identity,model_revision="b"*64)),
                   dict(identity=dict(self.identity,engine_revision="other")),
                   dict(identity=dict(self.identity,execution_config="changed"))):
            with self.assertRaises(ValueError):self.run_probe(**kw)
        self.assertEqual(len(self.mock.calls),7)
    def test_corrupt_gap_refused(self):
        with self.assertRaises(Pause):self.run_probe(pause_after(7))
        with ProbeCheckpoint(self.path,self.identity) as cp:
            with cp.db:cp.db.execute("DELETE FROM cases WHERE ordinal=3")
        with self.assertRaises(ValueError):self.run_probe()
        self.assertEqual(len(self.mock.calls),7)
    def test_no_overwrite_existing_noncheckpoint(self):
        self.path.write_bytes(b"not a database")
        with self.assertRaises((ValueError,__import__("sqlite3").DatabaseError)):self.run_probe()
        self.assertEqual(self.path.read_bytes(),b"not a database")
        self.assertEqual(len(self.mock.calls),0)
    def test_reject_raw_fields_and_false_exact(self):
        from probe_checkpoint import validate
        row=probe.cases(103)[0]
        safe=dict(id=row["id"],domain=row["domain"],completed=True,correct=True,diagnostic="exact")
        self.assertEqual(validate(safe,row),safe)
        for bad in (dict(safe,answer="private"),dict(safe,correct=False),dict(safe,completed=False),
                    dict(safe,total_ms=float("nan")),dict(safe,id="different"),dict(safe,finish="raw text")):
            with self.assertRaises(ValueError):validate(bad,row)
    def test_stale_writer_rejected(self):
        rows=probe.cases(103);scope={"suite":"synthetic"}
        with ProbeCheckpoint(self.path,self.identity) as a:
            a.begin(rows,scope)
            with ProbeCheckpoint(self.path,self.identity) as b:
                b.begin(rows,scope)
                row=dict(id=rows[0]["id"],domain=rows[0]["domain"],completed=True,correct=True,diagnostic="exact")
                a.append(row)
                with self.assertRaises(__import__("sqlite3").IntegrityError):b.append(row)
                self.assertEqual(a.db.execute("SELECT count(*) FROM cases").fetchone()[0],1)

if __name__=="__main__":unittest.main()
