import json,tempfile,unittest
from pathlib import Path
from forge_intelligence import build_context,approval_fingerprint,assert_approval,classify,job_history
class ForgeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name).resolve()
        self.params={"project":"A","repo":"a/b","checkout":str(self.root),"commit":"sha","branch":"main"}
        self.identity={"path":"fixture","size":1,"mtime_ns":1}
    def tearDown(self):self.temp.cleanup()
    def test_manifest_changes(self):
        p=self.root/"Package.swift";p.write_text("A")
        f=approval_fingerprint(self.params,build_context(self.root,"swift-test",self.identity))
        p.write_text("B")
        g=approval_fingerprint(self.params,build_context(self.root,"swift-test",self.identity))
        self.assertNotEqual(f,g)
        with self.assertRaises(ValueError):assert_approval({"build_fingerprint":f},{"build_fingerprint":g})
    def test_token_not_bound(self):
        (self.root/"Package.swift").write_text("A")
        c=build_context(self.root,"swift-test",self.identity)
        self.assertEqual(approval_fingerprint({**self.params,"session":"one"},c),approval_fingerprint({**self.params,"session":"two"},c))
        assert_approval({"build_fingerprint":"same"},{"build_fingerprint":"same"})
        with self.assertRaises(ValueError):assert_approval({},{"build_fingerprint":"same"})
    def test_optional_lockfile(self):
        (self.root/"Package.swift").write_text("A")
        a=build_context(self.root,"swift-test",self.identity)
        (self.root/"Package.resolved").write_text("B")
        b=build_context(self.root,"swift-test",self.identity)
        self.assertNotEqual(a,b)
    def test_cmake_mismatch(self):
        (self.root/"CMakeLists.txt").write_text("A");(self.root/"build").mkdir()
        (self.root/"build/CMakeCache.txt").write_text("CMAKE_HOME_DIRECTORY:INTERNAL=/wrong")
        with self.assertRaises(ValueError):build_context(self.root,"cmake-build",self.identity)
    def test_log_markers(self):
        d=classify(b"example.swift: warning: test\nerror: no such module\n")
        self.assertEqual(d["markers"]["compiler_warning"],1);self.assertEqual(d["markers"]["missing_dependency"],1)
        self.assertFalse(d["raw_lines_transferred"])
    def test_history(self):
        r={"kind":"swift-test","status":"succeeded","started":"2026-01-01T00:00:00+00:00","finished":"2026-01-01T00:00:02+00:00","params":json.dumps({"project":"A","build_fingerprint":"a"*64})}
        self.assertIsNone(job_history([r])[0]["median_success_seconds"])
        self.assertEqual(job_history([r]*5)[0]["median_success_seconds"],2)
        r2={**r,"params":json.dumps({"project":"A","build_fingerprint":"b"*64})}
        self.assertEqual(len(job_history([r,r2])),2)
