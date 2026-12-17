import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from oracle import connect, acquire, release, record, project_policy, load, ROOT
class OracleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.db=connect(Path(self.tmp.name)/"test.db")
    def tearDown(self):
        self.db.close(); self.tmp.cleanup()
    def test_conflict(self):
        token=acquire(self.db,"Owner/Repo","session-a")
        with self.assertRaises(ValueError): acquire(self.db,"owner/repo","session-b")
        with self.assertRaises(ValueError): release(self.db,"Owner/Repo","session-a","bad")
        release(self.db,"owner/repo","session-a",token)
        acquire(self.db,"Owner/Repo","session-b")
    def test_independent_repos(self):
        acquire(self.db,"owner/one","a"); acquire(self.db,"owner/two","b")
    def test_evidence(self):
        record(self.db,"Project","session","validated","test passed","test log")
        row=self.db.execute("SELECT * FROM evidence").fetchone()
        self.assertEqual(row["attribution"],"session_reported_not_independently_verified")
        with self.assertRaises(ValueError): record(self.db,"P","S","validated","pass","")
    def test_profiles(self):
        conf=load(ROOT/"config.json"); policy=load(ROOT/"protocol.json")
        self.assertEqual(len(policy["sections"]),37)
        self.assertEqual(len(policy["profiles"]),10)
        for s in conf["streams"]:
            p=project_policy(conf,policy,s["name"])
            self.assertTrue(p["workflow"]["checks"])
        with self.assertRaises(ValueError): project_policy(conf,policy,"unknown")
    def test_self_project(self):
        conf=load(ROOT/"config.json");policy=load(ROOT/"protocol.json")
        p=project_policy(conf,policy,"oracle")
        self.assertEqual(p["name"],"ORACLE");self.assertEqual(p["profile"],"infrastructure")
