import unittest,tempfile
from pathlib import Path
from coordination import connect,add_dependency,add_benchmark,compare,add_note,search_knowledge
class CoordinationTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.db=connect(Path(self.t.name)/"test.db")
    def tearDown(self):
        self.db.close(); self.t.cleanup()
    def test_graph_cycle(self):
        add_dependency(self.db,"A","B","candidate","ref"); add_dependency(self.db,"B","C","verified","ref")
        with self.assertRaises(ValueError): add_dependency(self.db,"C","A","candidate","ref")
    def test_benchmark(self):
        for v in (10,8): add_benchmark(self.db,"P","latency","ms",v,"same input","commit","log")
        add_benchmark(self.db,"P","latency","ms",100,"different input","commit","log")
        self.assertEqual(compare(self.db,"P","latency","ms","same input")["percent_delta"],-20)
        self.assertEqual(compare(self.db,"P","latency","ms","different input")["status"],"insufficient_comparable_observations")
    def test_no_nan(self):
        with self.assertRaises(ValueError): add_benchmark(self.db,"P","m","u",float("nan"),"context","commit","ref")
    def test_knowledge(self):
        add_note(self.db,"knowledge","P","test","summary 100%","reference")
        self.assertEqual(len(search_knowledge(self.db,"100%","P")),1)
        self.assertEqual(len(search_knowledge(self.db,"100%","Q")),0)

