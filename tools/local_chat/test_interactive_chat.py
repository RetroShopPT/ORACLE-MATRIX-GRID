import unittest
from interactive_chat import evaluate,quick_reply,GIB
def host():
    return {"free_bytes":37*GIB,"logical_cores":10,"load_1m":4,"compilation_gate":{"metrics":{"pressure":"normal","swap_mib":2700,"initial_swap_mib":2700,"cpu_idle_percent":85}}}
class Tests(unittest.TestCase):
    def test_allowed_small_chat(self):self.assertTrue(evaluate(host(),True,{},0,55)["allowed"])
    def test_disk(self):
        h=host();h["free_bytes"]=25*GIB;self.assertFalse(evaluate(h,True,{},0,55)["allowed"])
    def test_reserved_and_building(self):
        self.assertFalse(evaluate(host(),True,{"clang":1},0,55)["allowed"])
        self.assertFalse(evaluate(host(),True,{},1,55)["allowed"])
    def test_pressure_swap(self):
        h=host();h["compilation_gate"]["metrics"]["swap_mib"]=3100
        self.assertFalse(evaluate(h,True,{},0,55)["allowed"])
        self.assertFalse(evaluate(host(),True,{},0,20)["allowed"])
    def test_greeting(self):
        self.assertIsNotNone(quick_reply("Olá!"));self.assertIsNone(quick_reply("Olá, quem foi Camões?"))
if __name__=="__main__":unittest.main()
