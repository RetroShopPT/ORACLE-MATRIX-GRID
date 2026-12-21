import hashlib, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import stage

class StageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.payload=b'{"problem":"synthetic"}\n'
        self.digest=hashlib.sha256(self.payload).hexdigest()
        self.source={"id":"example/sample","revision":"a"*40,"license":"mit","policy":"review only","files":[["data.jsonl",self.digest,len(self.payload),"unassigned"]]}
        self.dest=self.root/"raw-quarantine"/"example--sample"/("a"*40)/"data.jsonl"

    def test_digest_size(self):
        self.root.joinpath("file").write_bytes(self.payload)
        self.assertTrue(stage.matches(self.root/"file",self.digest,len(self.payload)))
        self.assertFalse(stage.matches(self.root/"file",self.digest,1))
        self.assertFalse(stage.matches(self.root/"file","0"*64,None))

    def test_path_escape(self):
        for name in ("../escape","/absolute","x/../../outside","x\\y"):
            with self.subTest(name=name),self.assertRaises(ValueError):
                stage.validate_entry(self.source,[name,self.digest,1,"unassigned"])

    def test_invalid_revision(self):
        with self.assertRaises(ValueError):
            stage.validate_entry(dict(self.source,revision="main"),self.source["files"][0])

    def test_reuse_verified_never_downloads(self):
        self.dest.parent.mkdir(parents=True)
        self.dest.write_bytes(self.payload)
        with patch.object(stage.subprocess,"run") as run:
            self.assertEqual(stage.stage(self.root,[self.source]),0)
            run.assert_not_called()
        rec=json.loads((self.root/"stage-result.json").read_text())["records"][0]
        self.assertEqual(rec["status"],"already_verified")
        self.assertFalse(rec["eligible_for_training"])

    def test_corrupt_existing_preserved(self):
        self.dest.parent.mkdir(parents=True)
        self.dest.write_bytes(b"bad")
        with patch.object(stage.subprocess,"run") as run:
            self.assertEqual(stage.stage(self.root,[self.source]),1)
            run.assert_not_called()
        self.assertEqual(self.dest.read_bytes(),b"bad")

    def test_valid_download_published_atomically(self):
        def fake(cmd,check):
            Path(cmd[cmd.index("--output")+1]).write_bytes(self.payload)
        with patch.object(stage.shutil,"disk_usage",return_value=type("Usage",(),{"free":30*1024**3})()),patch.object(stage.subprocess,"run",side_effect=fake):
            self.assertEqual(stage.stage(self.root,[self.source]),0)
        self.assertEqual(self.dest.read_bytes(),self.payload)
        self.assertFalse(self.dest.with_name("data.jsonl.partial").exists())

    def test_invalid_download_kept_in_quarantine(self):
        def fake(cmd,check):
            Path(cmd[cmd.index("--output")+1]).write_bytes(b"wrong")
        with patch.object(stage.shutil,"disk_usage",return_value=type("Usage",(),{"free":30*1024**3})()),patch.object(stage.subprocess,"run",side_effect=fake):
            self.assertEqual(stage.stage(self.root,[self.source]),1)
        self.assertFalse(self.dest.exists())

    def test_low_disk_blocks_transfer(self):
        with patch.object(stage.shutil,"disk_usage",return_value=type("Usage",(),{"free":1024})()),patch.object(stage.subprocess,"run") as run:
            self.assertEqual(stage.stage(self.root,[self.source]),1)
            run.assert_not_called()
    def test_pause_blocks_transfer(self):
        (self.root/"PAUSE_STAGE").touch()
        with patch.object(stage.shutil,"disk_usage",return_value=type("Usage",(),{"free":30*1024**3})()),patch.object(stage.subprocess,"run") as run:
            self.assertEqual(stage.stage(self.root,[self.source]),1)
            run.assert_not_called()

if __name__=="__main__":
    unittest.main()
