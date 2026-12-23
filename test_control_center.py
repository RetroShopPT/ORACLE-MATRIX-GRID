import unittest
from control_center import collect,web,markdown
class ControlCenterTests(unittest.TestCase):
    def test_dashboard_escape(self):
        d=collect(); d["capabilities"]["<script>"]="bad<script>"
        page=web(d)
        self.assertIn("&lt;script&gt;",page); self.assertNotIn("bad<script>",page)
    def test_matrix_branding_preserves_raw_state(self):
        d=collect(); d["capabilities"]["OLIE model <probe>"]="legacy payload"
        page=web(d)
        for name in ("ORACLE / MATRIX GRID", "MORPHEUS", "NEO", "NEBU", "#70f5a1"):
            self.assertIn(name,page)
        self.assertIn("NEO model &lt;probe&gt;",page)
        self.assertIn("OLIE model <probe>",d["capabilities"])
        self.assertIn("legacy payload",page)
        self.assertIn("No automatic stable promotion",page)
    def test_readiness(self):
        d=collect(); self.assertEqual(d["protocol_sections"],37)
        self.assertFalse(d["release_ready"]); self.assertIn("Release candidate",markdown(d))

