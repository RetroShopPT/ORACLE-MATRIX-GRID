import ast, json, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import self_evolution as e

class EvolutionTests(unittest.TestCase):
    def test_equivalent(self):
        trees=[ast.parse("class C:\n def f(self):\n  return [x for x in range(3)]")]
        self.assertEqual(e.signature(trees,"walk"),e.signature(trees,"stack"))
        r=e.experiment(trees,"walk")
        self.assertTrue(r["audit_passed"]);self.assertIn(r["selected"],e.STRATEGIES)
        self.assertEqual(r["samples_per_strategy"],7)
    def test_reject_unknown(self):
        with self.assertRaises(ValueError):e.signature([],"unknown")
    def test_rollback(self):
        original=e.signature
        def faulty(trees,strategy):
            return [[] for _ in trees] if strategy=="stack" else original(trees,strategy)
        with patch.object(e,"signature",side_effect=faulty):
            r=e.experiment([ast.parse("x=1")],"stack")
        self.assertFalse(r["audit_passed"]);self.assertTrue(r["rollback"]);self.assertEqual(r["selected"],"walk")
    def test_private_and_limit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"db"
            db=e.private_db(p);db.close()
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            p.chmod(0o644)
            with self.assertRaises(ValueError):e.private_db(p)
    def test_pause_disk(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"self-evolution.paused").touch()
            self.assertEqual(e.run_cycle(p,p)["status"],"paused")
            (p/"self-evolution.paused").unlink()
            with patch.object(e,"disk_floor_ok",return_value=False):
                self.assertEqual(e.run_cycle(p,p)["status"],"deferred")
    def test_cycle_dedup_and_repair(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);h={"host":{"gate":{"heavy_builds":"eligible_for_review"},"free_gib":26}}
            def fake_git(root,*args):return b"a"*40 if args[0]=="rev-parse" else b""
            with patch.object(e,"disk_floor_ok",return_value=True),patch.object(e,"snapshot",return_value=h),patch.object(e,"unoccupied",return_value=True),patch.object(e,"git",side_effect=fake_git),patch.object(e,"source_trees",return_value=[ast.parse("x=1")]):
                first=e.run_cycle(p,p,auto=True)
                self.assertTrue(first["audit_passed"])
                (p/"SELF-EVOLUTION.md").unlink()
                self.assertEqual(e.run_cycle(p,p)["status"],"already_observed")
                self.assertTrue((p/"SELF-EVOLUTION.md").exists())
                self.assertEqual(e.status(p)["cycles"],1)
    def test_busy_or_dirty(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);h={"host":{"gate":{"heavy_builds":"eligible_for_review"},"free_gib":26}}
            with patch.object(e,"disk_floor_ok",return_value=True),patch.object(e,"snapshot",return_value=h),patch.object(e,"unoccupied",return_value=False):
                self.assertEqual(e.run_cycle(p,p)["status"],"deferred")
            with patch.object(e,"disk_floor_ok",return_value=True),patch.object(e,"snapshot",return_value=h),patch.object(e,"unoccupied",return_value=True),patch.object(e,"git",side_effect=[b"a"*40,b"M file"]):
                self.assertEqual(e.run_cycle(p,p)["reason"],"dirty checkout")
