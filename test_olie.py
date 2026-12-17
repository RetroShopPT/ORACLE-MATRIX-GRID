import json,tempfile,unittest
from pathlib import Path
from olie import connect,chunk_text,cosine,lexical
class OLIETests(unittest.TestCase):
    def test_chunks(self):
        chunks=chunk_text("word "*300,80);self.assertTrue(chunks);self.assertTrue(all(len(x)<=80 for x in chunks))
    def test_cosine(self):
        self.assertAlmostEqual(cosine([1,0],[1,0]),1);self.assertEqual(cosine([1,0],[0,1]),0);self.assertEqual(cosine([0,0],[0,0]),0)
    def test_project_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            db=connect(Path(d)/"db.sqlite")
            with db:
                db.execute("INSERT INTO chunks VALUES(?,?,?,?)",("A","README.md","sha","compiler optimization"))
                db.execute("INSERT INTO chunks VALUES(?,?,?,?)",("B","private.md","sha","compiler secret"))
            r=lexical(db,"A","compiler")
            self.assertEqual(len(r),1);self.assertEqual(r[0]["path"],"README.md");self.assertNotIn("secret",json.dumps(r));db.close()
