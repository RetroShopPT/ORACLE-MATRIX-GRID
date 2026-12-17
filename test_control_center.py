import unittest
from control_center import collect,web,markdown
class ControlCenterTests(unittest.TestCase):
    def test_dashboard_escape(self):
        d=collect(); d["capabilities"]["<script>"]="bad<script>"
        page=web(d)
        self.assertIn("&lt;script&gt;",page); self.assertNotIn("bad<script>",page)
    def test_readiness(self):
        d=collect(); self.assertEqual(d["protocol_sections"],37)
        self.assertFalse(d["release_ready"]); self.assertIn("Release candidate",markdown(d))

