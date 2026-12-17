import tempfile,unittest
from pathlib import Path
from contextlib import closing
import plugin_learning as p
class PluginTests(unittest.TestCase):
    def setUp(self):
        self.reg=p.registry()
        # Simulated connector availability only, never modify the shipped catalog.
        for item in self.reg["plugins"]:item["advertised_tools"]=1
    def test_default_catalog_disabled(self):
        self.assertEqual(p.plan(p.registry(),[],"git_review","public")["connector_candidates"],[])
    def test_private(self):
        self.assertEqual(p.plan(self.reg,[],"git_review","private")["connector_candidates"],[])
    def test_dedup(self):
        with tempfile.TemporaryDirectory() as d,closing(p.connect(Path(d)/"db")) as db:
            self.assertTrue(p.record(db,self.reg,"git_review","github","example","verified_success",12))
            self.assertFalse(p.record(db,self.reg,"git_review","github","example","verified_success",12))
            self.assertEqual(p.summary(db)[0]["samples"],1)
            with self.assertRaises(ValueError):p.record(db,self.reg,"git_review","wolfram","other","verified_success",1)
    def test_learn(self):
        with tempfile.TemporaryDirectory() as d,closing(p.connect(Path(d)/"db")) as db:
            for i in range(3):p.record(db,self.reg,"git_review","github","example"+str(i),"verified_success",12)
            self.assertEqual(p.plan(self.reg,p.summary(db),"git_review","public")["connector_candidates"][0],"github")
            for i in range(3):p.record(db,self.reg,"technical_research","context7","other"+str(i),"verified_success",12)
            self.assertEqual(p.plan(self.reg,p.summary(db),"git_review","public")["connector_candidates"][0],"github")
    def test_unverified(self):
        r=[{"plugin":"github","route":"git_review","verified_success":0,"failed":0,"unverified":20}]
        self.assertEqual(p.plan(self.reg,r,"git_review","public")["connector_candidates"][0],"remote_desktop_commander")
