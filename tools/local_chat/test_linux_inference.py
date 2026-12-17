import os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import linux_inference as m
class Tests(unittest.TestCase):
    def test_validate_rejects_bad_model(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);exe=p/"llama-cli";exe.write_text("test");exe.chmod(0o700)
            weight=p/"model.gguf";weight.write_bytes(b"bad!")
            with self.assertRaises(ValueError):m.validate(exe,weight)
            weight.write_bytes(b"GGUFtest")
            self.assertEqual(m.validate(exe,weight),(exe.resolve(),weight.resolve()))
    def test_reserve_and_missing(self):
        with patch("linux_inference.shutil.disk_usage",return_value=type("D",(),{"free":1})()):
            self.assertFalse(m.gate(".",None)["allowed"])
    def test_bounded_call(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); exe=p/"llama-cli";model=p/"m.gguf"
            with patch("linux_inference.gate",return_value={"allowed":True}),patch("linux_inference.subprocess.run",return_value=subprocess.CompletedProcess([],0,b"ola",b"")) as run:
                self.assertIn("ola",m.infer(p,(exe,model),"teste"))
                args=run.call_args.args[0]
                self.assertIn("--offline",args);self.assertEqual(args[args.index("-ngl")+1],"0")
                self.assertEqual(run.call_args.kwargs["timeout"],120)
                self.assertNotIn("teste",args)
    def test_configuration_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);exe=p/"llama-cli";exe.touch();exe.chmod(0o700);weight=p/"m.gguf";weight.write_bytes(b"GGUF")
            with patch.object(m,"CONFIG",p/"conf"/"llama.json"):
                m.configure(exe,weight);self.assertEqual(m.configuration(),(exe.resolve(),weight.resolve()))
if __name__=="__main__":unittest.main()
