import tempfile
import unittest
from pathlib import Path
from tools.oracle_routing_v1.project_rag import retrieve_snapshot
from tools.olie_project_teacher.knowledge import connect


class TestPinned(unittest.TestCase):
    def test_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "facts.sqlite3"
            db = connect(file)
            sha = "b" * 40
            db.execute("INSERT INTO projects VALUES(?,?,?,?,?)", ("org/ark","main","private",None,"digest"))
            db.execute("INSERT INTO facts(id,repo,source_commit,source_path,topic,fact,reviewed) "
                       "VALUES(?,?,?,?,?,?,1)", ("id", "org/ark", sha, "doc", "NEON", "NEON example"))
            db.commit()
            db.close()
            def search(*args):
                return {"project": "ark", "evidence": [{"commit": sha}, {"commit": "a"*40}]}
            r = retrieve_snapshot(file, "ark", sha, "NEON", scopes={"ark": "org/ark"}, search=search)
            self.assertEqual(len(r["reviewed"]), 1)
            self.assertEqual(r["indexed"], [{"commit": sha}])
            with self.assertRaises(ValueError):
                retrieve_snapshot(file, "ark", sha, "NEON", scopes={}, search=search)
