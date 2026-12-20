import json
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from knowledge import connect, ingest_manifest
from conversation_runtime import migrate, snapshot, TAG
from conversation import stage

class TestRuntime(unittest.TestCase):
    def test_backup_migration_idempotency_and_readonly_status(self):
        for newline in ("\n","\r\n"):
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)
                dbp=p/"reviewed-v1.sqlite3"
                with closing(connect(dbp)) as db:
                    ingest_manifest(db,{"schema_version":1,"repositories":[{"repository":"x/y","default_branch":"main","visibility":"private","readme_blob_sha":None}]},approved=True)
                bridge=p/"bridge.py"
                original=("import platform"+newline+"def ask(http,endpoint,question):"+newline+"    node = platform.node()"+newline+"    return node"+newline).encode()
                bridge.write_bytes(original)
                migrate(p)
                snap=json.loads(snapshot(dbp))
                self.assertEqual(snap["projects"],1)
                self.assertEqual(snap["candidates"],0)
                self.assertIn(TAG.strip(),bridge.read_text())
                backups=list(p.glob("reviewed-v1.sqlite3.pre-conversation-*"))
                self.assertEqual(len(backups),1)
                self.assertEqual(next(p.glob("bridge.py.pre-conversation-*")).read_bytes(),original)
                migrate(p)
                self.assertEqual(len(list(p.glob("reviewed-v1.sqlite3.pre-conversation-*"))),1)
                with closing(connect(dbp)) as db:
                    stage(db,[{"repo":"x/y","topic":"timing","summary":"Match reference bus.","kind":"decision","source_ref":"chat:test","observed_date":"2026-12-20"}],approved=True)
                after=json.loads(snapshot(dbp))
                self.assertEqual(after["review_required"],1)
                self.assertNotEqual(snap["candidate_digest"],after["candidate_digest"])
                self.assertNotIn("Match reference bus",str(after))
    def test_unknown_bridge_is_not_modified(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"bridge.py").write_text("pass")
            with self.assertRaises(ValueError): migrate(p)
            self.assertEqual((p/"bridge.py").read_text(),"pass")
            self.assertFalse((p/"reviewed-v1.sqlite3").exists())

if __name__=="__main__": unittest.main()
