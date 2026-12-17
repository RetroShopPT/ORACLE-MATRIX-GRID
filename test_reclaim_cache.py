import os,tempfile,time,unittest
from pathlib import Path
from reclaim_cache import paths
class CacheTests(unittest.TestCase):
    def test_only_stale_extracted_app(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve();r=base/'Sparkle_generate_appcast';r.mkdir()
            old=r/('a'*64);old.mkdir();(old/'A.app').mkdir();os.utime(old,(time.time()-90000,)*2)
            fresh=r/('b'*64);fresh.mkdir();(fresh/'B.app').mkdir()
            bad=r/('c'*64);bad.mkdir();(bad/'source.zip').touch();os.utime(bad,(time.time()-90000,)*2)
            self.assertEqual(list(paths(base)),[(old,'sparkle')])
