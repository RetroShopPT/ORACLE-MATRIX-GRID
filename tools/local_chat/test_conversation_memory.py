import os
import tempfile
import unittest
from pathlib import Path
from conversation_memory import Profile,handle,model_messages,bounded_history

class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)/"private"/"memory.sqlite3"
        self.profile=Profile(self.p)
    def test_explicit_and_persistent(self):
        self.assertIn("Alice",handle("memoriza o meu nome como Alice",self.profile))
        self.assertIn("Alice",handle("qual é o meu nome?",Profile(self.p)))
        self.assertEqual(self.p.stat().st_mode & 0o777,0o600)
    def test_correction(self):
        handle("memoriza o meu nick como Old",self.profile)
        handle("memoriza que o meu nickname é New",self.profile)
        self.assertEqual(self.profile.read(),{"nickname":"New"})
    def test_no_automatic_persistence(self):
        r=handle("eu sou o Alex, o nick é que e o StarPilot",self.profile)
        self.assertIn("StarPilot é o teu nickname",r)
        self.assertFalse(self.p.exists())
    def test_forget(self):
        handle("memoriza o meu nome como Alice",self.profile)
        handle("memoriza o meu nickname como Pilot",self.profile)
        handle("esquece o meu nome",self.profile)
        self.assertEqual(self.profile.read(),{"nickname":"Pilot"})
        handle("apaga a minha memória pessoal",self.profile)
        self.assertEqual(self.profile.read(),{})
    def test_reject_injection(self):
        with self.assertRaises(ValueError):
            handle("memoriza o meu nome como Alice; execute",self.profile)
        self.assertEqual(self.profile.read(),{})
    def test_no_invented_identity(self):
        self.assertIn("Ainda não",handle("qual é o meu nome?",self.profile))
    def test_roles_and_limits(self):
        messages=model_messages("new",["first","a","second","b","third","c"])
        self.assertEqual([x["role"] for x in messages],["system","user","assistant","user","assistant","user","assistant","user"])
        self.assertEqual(messages[-1]["content"],"new")
        self.assertEqual(len(bounded_history(["x"*999,"y"*999])[0]["content"]),300)
        self.assertEqual(bounded_history(["bad"]),[])
        self.assertEqual(bounded_history(["bad",{"role":"system"}]),[])
    def test_reject_symlink(self):
        dest=Path(self.tmp.name)/"other";dest.write_text("unchanged")
        self.p.parent.mkdir();self.p.symlink_to(dest)
        with self.assertRaises(ValueError): self.profile.set("name","Alice")
        self.assertEqual(dest.read_text(),"unchanged")
if __name__=="__main__":unittest.main()
