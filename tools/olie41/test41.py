import tempfile
from pathlib import Path
import curriculum41 as c
from collections import Counter
import unittest

class Curriculum(unittest.TestCase):
 def test_rollover(self):
    with tempfile.TemporaryDirectory() as tmp:
        old=c.DIR
        try:
            c.DIR=Path(tmp)
            c.generate.cache_clear()
            previous=set()
            for g in (1,2):
                rows,sha=c.generate(g)
                self.assertEqual(len(set(x['id'] for x in rows)),60000)
                self.assertEqual(Counter(x['domain'] for x in rows),{d:10000 if i<4 else 5000 for i,d in enumerate(c.DOM)})
                prompts={x['prompt'] for x in rows}
                self.assertFalse(prompts & previous)
                previous=prompts
                for k in range(600):
                    plan=c.plan(36+600*(g-1)+k)
                    self.assertEqual((plan['generation'],plan['shard']),(g,k))
                    _,batch=c.batch41(g,k,plan['domain'])
                    self.assertEqual([len(x) for x in batch.values()],[80,10,10])
                c.generate.cache_clear()
                self.assertEqual(c.generate(g)[1],sha)
        finally:
            c.generate.cache_clear()
            c.DIR=old

if __name__=='__main__':unittest.main()
