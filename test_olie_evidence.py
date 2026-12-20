"""Run with python3 -m unittest test_olie_evidence from the repository root."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import olie
from olie_intelligence import fuse


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "olie" / "memory.sqlite3"
        self.path.parent.mkdir(mode=0o700)
        self.db = olie.connect(self.path)
        self.addCleanup(self.db.close)
        for project in ("local", "other"):
            self.db.execute("INSERT INTO chunks VALUES(?,?,?,?)", (
                project, "README.md", project, "context " * 44 + "IRQ7 uses vector 31"))
        self.db.execute("INSERT INTO vectors VALUES(1,'pt',1,2,'[1,0]')")
        self.db.commit()

    def test_tail_and_scope(self):
        for question in ("Onde está IRQ7?", "What is IRQ7?", "IRQ7 " * 15):
            rows = olie.lexical(self.db, "local", question)
            self.assertEqual([r["commit_id"] for r in rows], ["local"])
            self.assertIn("IRQ7 uses vector 31", rows[0]["excerpt"])
            self.assertLessEqual(len(rows[0]["excerpt"]), 240)
            self.assertNotIn("chunk_id", rows[0])

    def test_query_bound(self):
        question = "podes explicar como e onde está a informação do projeto para o IRQ7"
        self.assertTrue(olie.lexical(self.db, "local", question))
        self.assertEqual(olie.lexical(self.db, "local", '"*()'), [])
        self.assertEqual(olie.lexical(self.db, "local", "IRQ7", 0), [])

    def test_hybrid_single_citation(self):
        (self.root / "worker.lock").touch()
        with patch.multiple(olie, STATE=self.root, HOME=self.path.parent, DB=self.path), \
                patch.object(olie, "guardian", return_value={"allowed": True}), \
                patch.object(olie, "embeddings", return_value=([[1, 0]], 1)):
            result = olie.search("local", "IRQ7", True, "pt")
        hits = fuse(result["lexical"], result["semantic"])
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["methods"], ["lexical", "semantic"])
        self.assertIn("IRQ7", hits[0]["excerpt"])
