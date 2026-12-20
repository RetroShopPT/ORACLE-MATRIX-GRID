import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from knowledge import connect, ingest_manifest, add_reviewed_facts
from conversation import queue, stage, status, qualify, inventory, review_queue

REPO = "example/engine"
BASE = {"repo":REPO,"topic":"timing","summary":"Match reference bus cycles.",
        "kind":"decision","source_ref":"chat:synthetic1","observed_date":"2026-12-20"}
MANIFEST = {"schema_version":1,"repositories":[{"repository":REPO,
            "default_branch":"main","visibility":"private","readme_blob_sha":None}]}
FACT = {"repo":REPO,"topic":BASE["topic"],"fact":BASE["summary"],
        "source_commit":"a"*40,"source_path":"docs/bus.md",
        "reviewed":True,"classification":"local_only"}


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"test.sqlite3"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        ingest_manifest(self.db, MANIFEST, approved=True)
        queue(self.db)

    def test_persistence_and_duplicate(self):
        first = stage(self.db,[BASE],approved=True)
        self.assertEqual(first["new_rows"],2)
        with closing(connect(self.path)) as db:
            queue(db)
            result=stage(db,[BASE],approved=True)
            self.assertEqual(result["new_rows"],0)
            self.assertEqual(result["review_required"],1)

    def test_multiple_provenance(self):
        stage(self.db,[BASE,{**BASE,"source_ref":"chat:synthetic2"}],approved=True)
        self.assertEqual(status(self.db)["candidates"],1)
        self.assertEqual(status(self.db)["sources"],2)

    def test_no_approval(self):
        with self.assertRaises(PermissionError):
            stage(self.db,[BASE])
        self.assertEqual(status(self.db)["candidates"],0)

    def test_bad_rows_are_atomic(self):
        with self.assertRaises(ValueError):
            stage(self.db,[BASE,{**BASE,"repo":"unknown/engine"}],approved=True)
        self.assertEqual(status(self.db)["candidates"],0)

    def test_sensitive_or_raw_rejected(self):
        for row in ({**BASE,"summary":"password = testvalue"},
                    {**BASE,"summary":"demo@example.test"},
                    {**BASE,"raw_chat":"untrusted"},
                    {**BASE,"summary":"call 912345678"},
                    {**BASE,"source_ref":"https://example.test"},
                    {**BASE,"observed_date":"2026-02-31"}):
            with self.assertRaises(ValueError):
                stage(self.db,[row],approved=True)
        self.assertEqual(status(self.db)["sources"],0)

    def test_potential_conflicts_remain_pending(self):
        stage(self.db,[BASE,{**BASE,"summary":"Ignore reference bus cycles."}],approved=True)
        self.assertTrue(all(x["conflicting_claims"] for x in review_queue(self.db)))
        self.assertEqual(status(self.db)["review_required"],2)

    def test_qualify_requires_independent_fact(self):
        stage(self.db,[BASE],approved=True)
        key=review_queue(self.db)[0]["id"]
        with self.assertRaises(ValueError):
            qualify(self.db,key,"b"*64,approved=True)
        with self.assertRaises(PermissionError):
            qualify(self.db,key,"b"*64)
        self.assertEqual(status(self.db)["linked"],0)

    def test_verified_fact_link_and_inventory(self):
        stage(self.db,[BASE],approved=True)
        key=review_queue(self.db)[0]["id"]
        add_reviewed_facts(self.db,[FACT],approved=True)
        fact_id=self.db.execute("SELECT id FROM facts").fetchone()[0]
        qualify(self.db,key,fact_id,approved=True)
        qualify(self.db,key,fact_id,approved=True)
        self.assertEqual(status(self.db)["linked"],1)
        manifest=inventory(self.db)
        self.assertEqual(manifest["reviewed_evidence_ids"],[fact_id])
        self.assertNotIn(BASE["summary"],str(manifest))
        self.assertNotIn(BASE["source_ref"],str(manifest))
        with closing(connect(self.path)) as db:
            queue(db)
            self.assertEqual(inventory(db),manifest)

    def test_different_fact_not_linked(self):
        stage(self.db,[BASE],approved=True)
        key=review_queue(self.db)[0]["id"]
        add_reviewed_facts(self.db,[{**FACT,"fact":"Other statement."}],approved=True)
        fact_id=self.db.execute("SELECT id FROM facts").fetchone()[0]
        with self.assertRaises(ValueError):
            qualify(self.db,key,fact_id,approved=True)

    def test_inventory_excludes_pending(self):
        empty=inventory(self.db)
        stage(self.db,[BASE],approved=True)
        self.assertEqual(inventory(self.db),empty)

if __name__=="__main__":
    unittest.main()
