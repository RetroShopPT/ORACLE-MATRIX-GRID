import unittest
from monitor import build_counts,render
from worker import recipes
class MonitorTests(unittest.TestCase):
    def test_build_counts(self):
        self.assertEqual(build_counts("/usr/bin/clang\n/usr/bin/clang\n/opt/bin/quartus_fit\n/bin/zsh\n/path/clang-helper\n"),{"clang":2,"quartus_fit":1})
    def test_unknown_tools(self):
        self.assertEqual(build_counts("Safari\npython3\nChatGPT\n"),{})
    def test_recipes(self):
        self.assertEqual(set(recipes()),{"self-test","refresh"})
        self.assertTrue(all(isinstance(step,list) for recipe in recipes().values() for step in recipe))
    def test_report(self):
        sample={"observed_at":"test","host":{"architecture":"arm64","logical_cores":10,"free_gib":20,"load_1m":1,"swap_used_mib":0,"gate":{"heavy_builds":"blocked","reasons":["disk"]}},"build_processes":{"clang":2}}
        self.assertIn("Build-tool processes observed: 2",render(sample))
        self.assertIn("**blocked**",render(sample))

