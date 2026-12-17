import os, sqlite3, time, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from maintenance import scan,safe_remove,execute,MIN_AGE
class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.home=Path(self.tmp.name).resolve(); self.d=self.home/"Library/Caches/Homebrew/downloads"; self.d.mkdir(parents=True)
        self.old=self.d/"test.incomplete"; self.old.write_text("test"); t=time.time()-MIN_AGE-60; os.utime(self.old,(t,t))
    def tearDown(self): self.tmp.cleanup()
    def test_only_stale_fragment(self):
        (self.d/"keep.tar.gz").write_text("keep"); (self.d/"new.incomplete").write_text("new"); (self.d/"link.incomplete").symlink_to(self.old)
        self.assertEqual([x["name"] for x in scan(self.home)],["test.incomplete"])
    def test_changed_file_preserved(self):
        row=scan(self.home)[0]; self.old.write_text("changed")
        self.assertFalse(safe_remove(self.home,row)); self.assertTrue(self.old.exists())
    def test_safe_remove(self):
        self.assertTrue(safe_remove(self.home,scan(self.home)[0])); self.assertFalse(self.old.exists())
    def test_lease_blocks(self):
        state=self.home/"state"; state.mkdir(); db=sqlite3.connect(state/"oracle.sqlite3"); db.execute("CREATE TABLE leases (repo TEXT)"); db.execute("INSERT INTO leases VALUES ('active')"); db.commit(); db.close()
        result=execute(self.home,scan(self.home),state,True)
        self.assertIn("Active ORACLE project reservation",result["blocked_reasons"]); self.assertTrue(self.old.exists())
    def test_no_database_blocks(self):
        state=self.home/"state"; state.mkdir()
        result=execute(self.home,scan(self.home),state,True)
        self.assertEqual(result["deleted_files"],0); self.assertTrue(self.old.exists())
    def test_preview_preserves(self):
        self.assertEqual(execute(self.home,scan(self.home),self.home,False)["deleted_files"],0); self.assertTrue(self.old.exists())
    def test_process_gate(self):
        state=self.home/"state"; state.mkdir(); db=sqlite3.connect(state/"oracle.sqlite3"); db.execute("CREATE TABLE leases (repo TEXT)"); db.commit(); db.close()
        with patch("maintenance.process_gate",return_value=({"clang":1},True)):
            self.assertEqual(execute(self.home,scan(self.home),state,True)["deleted_files"],0)
        self.assertTrue(self.old.exists())

