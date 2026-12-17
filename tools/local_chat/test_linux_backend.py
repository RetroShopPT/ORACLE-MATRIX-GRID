import pathlib, subprocess, tempfile, unittest
from unittest.mock import patch
from linux_backend import LinuxBackend
class TestLinux(unittest.TestCase):
    def test_index_and_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)
            subprocess.run(['git','init','-q',tmp],check=True)
            (p/'README.md').write_text('ORACLE MATRIX GRID compilações distribuídas')
            subprocess.run(['git','-C',tmp,'add','README.md'],check=True)
            subprocess.run(['git','-C',tmp,'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','fixture'],check=True)
            b=LinuxBackend(p)
            with patch('linux_backend.shutil.disk_usage',return_value=type('Disk',(),{'free':100*1024**3})()):
                self.assertIn('1 excertos',b.setup_index())
            self.assertIn('README.md',b.ask('Pesquisa RAG','ORACLE','distribuídas'))
            self.assertEqual(b.models(),[])
            self.assertFalse(b.guardian()['allowed'])
            with self.assertRaises(ValueError): b.ask('Chat MLX','ORACLE','teste')
    def test_disk_guard(self):
        b=LinuxBackend('.')
        with patch('linux_backend.shutil.disk_usage',return_value=type('Disk',(),{'free':1})()):
            with self.assertRaises(ValueError): b.setup_index()
if __name__=='__main__':unittest.main()

class TestProfileMode(unittest.TestCase):
    def test_memory_without_model(self):
        from conversation_memory import Profile
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)
            profile=Profile(p/"private"/"memory.sqlite3")
            b=LinuxBackend(p)
            with patch("conversation_memory.Profile",return_value=profile),patch("linux_backend.shutil.disk_usage",return_value=type("Disk",(),{"free":100*1024**3})()):
                self.assertIn("Pilot",b.ask("Memória pessoal","Perfil local","memoriza o meu nickname como Pilot"))
                self.assertIn("Pilot",b.ask("Memória pessoal","Perfil local","qual é o meu nickname?"))
                self.assertIn("removida",b.ask("Memória pessoal","Perfil local","esquece o meu nickname"))
