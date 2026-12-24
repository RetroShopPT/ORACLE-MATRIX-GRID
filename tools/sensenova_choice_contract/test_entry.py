import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import entry

class EntryTests(unittest.TestCase):
    def test_normal_disabled_and_unknown_never_construct_backend(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);flag=root/"flag.json"
            flag.write_text(json.dumps({"schema":1,"enabled":False,"scope":"synthetic_qa_only"}))
            with patch.object(entry,"make_native",side_effect=AssertionError("backend accessed")):
                self.assertIsNone(entry.handle("ordinary request",root,root,flag))
                self.assertEqual(entry.handle("/senseqa red-right",root,root,flag)["reason"],"feature_disabled")
                self.assertEqual(entry.handle("/senseqa /private/file",root,root,flag)["status"],"invalid_fixture")
if __name__=="__main__":unittest.main()
