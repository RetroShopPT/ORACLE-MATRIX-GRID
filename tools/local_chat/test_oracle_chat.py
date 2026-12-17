import unittest
from unittest.mock import Mock, patch
from oracle_chat import Backend, make_prompt, MODELS, PROMPT

class ChatTests(unittest.TestCase):
    def setUp(self):
        self.b=Backend.__new__(Backend)
        self.b.olie=Mock(); self.b.intel=Mock()
        self.b.models=lambda:[MODELS[0]]
        self.b.projects=lambda:["ORACLE"]
        self.b.olie.guardian.return_value={"allowed":False,"reasons":["swap"]}
        self.disk=patch("oracle_chat.shutil.disk_usage",return_value=Mock(free=30*1024**3))
        self.disk.start();self.addCleanup(self.disk.stop)
    def test_prompt(self):
        self.assertIn(PROMPT,make_prompt("Olá"))
        self.assertLessEqual(len(make_prompt("x"*700,("a"*900,"b"*900))),2048)
    def test_reject_long(self):
        with self.assertRaises(ValueError): make_prompt("x"*701)
    def test_gate(self):
        self.assertIn("swap",self.b.ask("Chat MLX",MODELS[0],"hello"))
        self.b.olie.llm.assert_not_called()
    def test_disk(self):
        with patch("oracle_chat.shutil.disk_usage",return_value=Mock(free=24*1024**3)):
            self.assertIn("25 GiB",self.b.ask("Chat MLX",MODELS[0],"hello"))
        self.b.olie.llm.assert_not_called()
    def test_invalid_model(self):
        with self.assertRaises(ValueError): self.b.ask("Chat MLX","../model","hello")
    def test_rag(self):
        self.b.intel.retrieve.return_value={"evidence":[{"id":"E1","path":"README.md","commit":"abc","excerpt":"example"}]}
        self.assertIn("[E1]",self.b.ask("Pesquisa RAG","ORACLE","gate"))
        self.b.intel.retrieve.assert_called_once_with("ORACLE","gate","pt",False,3)
        self.b.olie.llm.assert_not_called()
    def test_generated_candidate(self):
        self.b.olie.guardian.return_value={"allowed":True,"reasons":[]}
        self.b.olie.llm.return_value={"output":"example"}
        self.assertIn("experimental",self.b.ask("Chat MLX",MODELS[0],"hello"))
        self.assertEqual(self.b.olie.llm.call_args.args[2],128)
if __name__=="__main__":unittest.main()
