import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import sqlite3
from contextlib import closing
import community_setup as c

class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        (self.root/"oracle.py").write_text("# local fixture")
        (self.root/"config.json").write_text("{}")
        self.addCleanup(patch.stopall)
        patch("community_setup.ROOT",self.root).start()
        patch("community_setup.shutil.disk_usage",return_value=Mock(free=30*c.GIB)).start()
        patch("host_engine.project_checkout",return_value=(self.root,"example/public")).start()
    def test_doctor_read_only(self):
        self.assertEqual(c.inspect(self.root)["status"],"not_initialized")
        self.assertFalse((self.root/"state").exists())
    def test_initialize_idempotent(self):
        r=c.initialize(self.root)
        self.assertEqual(r["status"],"initialized")
        self.assertFalse(r["network"])
        db=self.root/"state"/"oracle.sqlite3"
        self.assertEqual(db.stat().st_mode&0o777,0o600)
        self.assertEqual((db.parent).stat().st_mode&0o777,0o700)
        with closing(sqlite3.connect(db)) as con:
            con.execute("INSERT INTO leases VALUES('a/b','s','token','time')");con.commit()
        c.initialize(self.root)
        with closing(sqlite3.connect(db)) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM leases").fetchone()[0],1)
        self.assertEqual(c.inspect(self.root)["status"],"initialized")
    def test_disk_gate(self):
        with patch("community_setup.shutil.disk_usage",return_value=Mock(free=25*c.GIB)):
            with self.assertRaises(ValueError):c.initialize(self.root)
        self.assertFalse((self.root/"state").exists())
    def test_state_symlink(self):
        other=self.root/"other";other.mkdir()
        (self.root/"state").symlink_to(other,target_is_directory=True)
        with self.assertRaises(ValueError):c.initialize(self.root)
        self.assertEqual(list(other.iterdir()),[])
    def test_database_symlink(self):
        state=self.root/"state";state.mkdir(mode=0o700)
        other=self.root/"outside";other.write_text("unchanged")
        (state/"oracle.sqlite3").symlink_to(other)
        with self.assertRaises(ValueError):c.initialize(self.root)
        self.assertEqual(other.read_text(),"unchanged")
    def test_insecure_existing_directory(self):
        state=self.root/"state";state.mkdir(mode=0o755)
        with self.assertRaises(ValueError):c.initialize(self.root)
        self.assertEqual(state.stat().st_mode&0o777,0o755)
    def test_index_opt_in(self):
        with patch("olie.index_docs",return_value={"chunks":3}) as index:
            c.initialize(self.root)
            index.assert_not_called()
            self.assertEqual(c.initialize(self.root,True)["index"],{"chunks":3})
            index.assert_called_once_with("ORACLE",str(self.root),"en",False)
    def test_unrelated_root(self):
        with tempfile.TemporaryDirectory() as d:
            other=Path(d).resolve()
            (other/"oracle.py").touch();(other/"config.json").touch()
            with self.assertRaises(ValueError):c.initialize(other)
            self.assertFalse((other/"state").exists())
if __name__=="__main__":unittest.main()
