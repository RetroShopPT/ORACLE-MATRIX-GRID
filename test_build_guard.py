import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import sys
from orchestrator import GIB
from build_guard import evaluate,runtime_ok
from scheduler import bounded_run

class BuildGuardTests(unittest.TestCase):
    def metrics(self,**changes):
        return {"pressure":"normal","swap_mib":2368,"initial_swap_mib":2368,"cpu_idle_percent":70,**changes}
    def test_existing_swap_not_permanent_block(self):
        result=evaluate(26*GIB,self.metrics(),True,{})
        self.assertEqual(result["status"],"eligible_for_review")
        self.assertEqual(result["max_jobs"],1)
    def test_guards(self):
        for metrics in (self.metrics(pressure="warning"),self.metrics(pressure="unknown"),self.metrics(cpu_idle_percent=20),self.metrics(cpu_idle_percent=None),self.metrics(swap_mib=4096),self.metrics(swap_mib=2500),self.metrics(initial_swap_mib=None)):
            self.assertEqual(evaluate(26*GIB,metrics,True,{})["status"],"blocked")
        for disk,observed,procs in ((25*GIB,True,{}),(26*GIB,False,{}),(26*GIB,True,{"clang":1})):
            self.assertEqual(evaluate(disk,self.metrics(),observed,procs)["status"],"blocked")
    def test_runtime(self):
        with patch("build_guard.memory_state",return_value={"pressure":"normal","swap_mib":2400}):
            self.assertTrue(runtime_ok(2368))
            self.assertFalse(runtime_ok(2200))
        with patch("build_guard.memory_state",return_value={"pressure":"critical","swap_mib":2400}):
            self.assertFalse(runtime_ok(2368))
    def test_runtime_stop_owns_process(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            checks=iter([True,False])
            result=bounded_run([sys.executable,"-c","import time;time.sleep(10)"],root,root/"log",5,resource_check=lambda:next(checks))
            self.assertEqual(result["exit_code"],126)
            self.assertTrue(result["resource_gate_reached"])
