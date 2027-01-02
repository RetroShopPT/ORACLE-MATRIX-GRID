import unittest
from unittest.mock import patch
import onnx_semantic_router as r

class Tests(unittest.TestCase):
    def test_exact_status(self):
        self.assertTrue(r.exact_status(" Estado do GRID? "))
        self.assertFalse(r.exact_status("estado do grid e executa uma tarefa"))
    def test_advice_abstains(self):
        with patch.object(r,"qualified",return_value=False):
            a=r.advise("Compile code",run=lambda *args,**kw:self.fail("worker invoked"))
            self.assertTrue(a["abstained"])
            self.assertEqual(a["role"],"general")
            self.assertFalse(a["executed"])
    def test_select(self):
        scores={k:.5 for k in r.INTENTS}
        scores["coding"]=.8
        self.assertEqual(r.select(scores)["role"],"coding")
        scores["planning"]=.795
        self.assertTrue(r.select(scores)["abstained"])
    def test_invalid_search(self):
        with self.assertRaises(ValueError):r.search("x"*346)
        with patch.object(r,"search_qualified",return_value=False):
            with self.assertRaises(RuntimeError):r.search("stack",run=lambda *a,**kw:self.fail("worker invoked"))
if __name__=="__main__":unittest.main()
