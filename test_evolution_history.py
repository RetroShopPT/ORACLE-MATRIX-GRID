import tempfile,sqlite3,unittest
from pathlib import Path
from evolution_history import collect_history
class HistoryTests(unittest.TestCase):
    def test_missing_is_empty(self):
        with tempfile.TemporaryDirectory() as d:self.assertEqual(collect_history(Path(d)),[])
    def test_counts_real_records(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c=sqlite3.connect(p/"self-evolution.sqlite3")
            c.execute("CREATE TABLE cycles(bucket INTEGER)")
            c.executemany("INSERT INTO cycles VALUES(?)",[(500000,),(500000,),(500024,)])
            c.commit();c.close()
            rows=collect_history(p)
            self.assertEqual([x["count"] for x in rows],[2,1])
            self.assertTrue(all(x["metric"]=="Evolution cycles" for x in rows))
