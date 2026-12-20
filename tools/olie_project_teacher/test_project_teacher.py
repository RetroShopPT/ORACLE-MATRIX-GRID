import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from contextlib import closing
from knowledge import connect, ingest_manifest, add_reviewed_facts, retrieve, status
from teacher import ask_local, assess, review_sections

SHA="a"*40
MANIFEST={"schema_version":1,"repositories":[{"repository":"example/ark","default_branch":"main","visibility":"private","readme_blob_sha":"b"*40}],"handoff":"untrusted text ignored"}
FACT={"repo":"example/ark","source_commit":SHA,"source_path":"docs/architecture.md","topic":"NEON","fact":"NEON snapshot backend matches scalar pixels.","reviewed":True,"classification":"local_only"}

class Tests(unittest.TestCase):
    def test_persistence_restart_idempotence_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"memory.sqlite3"
            with closing(connect(p)) as db:
                ingest_manifest(db,MANIFEST,approved=True)
                self.assertEqual(add_reviewed_facts(db,[FACT],approved=True)["added"],1)
                self.assertEqual(add_reviewed_facts(db,[FACT],approved=True)["added"],0)
            with closing(connect(p)) as db:
                self.assertEqual(status(db)["reviewed_facts"],1)
                self.assertEqual(status(db)["projects"],1)
                self.assertEqual(retrieve(db,"example/ark",SHA,"NEON")["status"],"retrieved")
                self.assertEqual(retrieve(db,"example/ark","c"*40,"NEON")["status"],"insufficient_evidence")
                self.assertEqual(retrieve(db,"example/other",SHA,"NEON")["status"],"insufficient_evidence")
    def test_no_approval_no_write(self):
        with tempfile.TemporaryDirectory() as d, closing(connect(Path(d)/"m")) as db:
            with self.assertRaises(PermissionError): ingest_manifest(db,MANIFEST)
            self.assertEqual(status(db)["projects"],0)
    def test_secret_and_unreviewed_rejected(self):
        with tempfile.TemporaryDirectory() as d, closing(connect(Path(d)/"m")) as db:
            ingest_manifest(db,MANIFEST,approved=True)
            for record in ({**FACT,"fact":"password = testvalue"},{**FACT,"reviewed":False},{**FACT,"repo":"other/repo"},{**FACT,"source_path":"../notes.md"}):
                with self.assertRaises(ValueError): add_reviewed_facts(db,[record],approved=True)
            self.assertEqual(status(db)["reviewed_facts"],0)
    def test_atomic_bad_catalog(self):
        with tempfile.TemporaryDirectory() as d, closing(connect(Path(d)/"m")) as db:
            with self.assertRaises(ValueError):
                ingest_manifest(db,{**MANIFEST,"repositories":MANIFEST["repositories"]+[{"repository":"bad"}]},approved=True)
            self.assertEqual(status(db)["projects"],0)
    def test_finish_reason(self):
        for reason,expected in [("length","incomplete_token_limit"),("stop","generation_stopped"),(None,"completion_unverified"),("tool_calls","not_final_answer")]:
            result=assess({"choices":[{"finish_reason":reason,"message":{"content":"text"}}]},512)
            self.assertEqual(result["status"],expected)
            self.assertEqual(result["complete"],reason=="stop")
            self.assertFalse(result["semantic_quality_verified"])
    def test_bound_loopback_and_single_call(self):
        calls=[]
        def http(url,payload,timeout):
            calls.append((url,payload,timeout))
            return {"choices":[{"finish_reason":"stop","message":{"content":"ok"}}]}
        self.assertTrue(ask_local(http,"http://127.0.0.1:8767","hello",512)["complete"])
        self.assertEqual(calls[0][1]["max_tokens"],512)
        with self.assertRaises(ValueError): ask_local(http,"https://external.example","x")
        with self.assertRaises(ValueError): ask_local(http,"http://127.0.0.1:8767","x",769)
        self.assertEqual(len(calls),1)
    def test_structure_rejects_truncation_duplicate_and_missing(self):
        required=("summary","priority","evidence")
        for a in ('{"summary":"x"', '{"summary":"x","priority":"x","evidence":"y"}','{"summary":"x"}'):
            self.assertEqual(review_sections(a,required)["status"],"review_required")
        self.assertEqual(review_sections('{"summary":"x","priority":"y","evidence":"z"}',required)["status"],"structure_pass")
    def test_503_propagates_no_retry(self):
        calls=[]
        def fail(*args,**kwargs):
            calls.append(1)
            raise HTTPError("http://127.0.0.1:8767",503,"guard",None,None)
        with self.assertRaises(HTTPError): ask_local(fail,"http://127.0.0.1:8767","test")
        self.assertEqual(len(calls),1)

if __name__=="__main__":
    unittest.main()
