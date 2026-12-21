import unittest,json,tempfile
from pathlib import Path
from evolution import summary,practice
class Test(unittest.TestCase):
    def test_decisions(self):
        with tempfile.TemporaryDirectory() as d:
            paths=[]
            for i,g in enumerate([0,-1,0,1]):
                p=Path(d)/str(i)
                p.write_text(json.dumps(dict(domain='arm64',evaluation_scope='s',scores=dict(validation=dict(baseline=1,candidate=1+g,regressions=0)))))
                paths.append(p)
            self.assertEqual(summary(paths[:2]),[])
            self.assertEqual(summary(paths),[['arm64','s']])
            self.assertEqual(summary(paths[::-1]),[])
    def test_pairs(self):
        for seed in range(10):
            a=practice('arm64',seed)
            b=practice('m68k',seed)
            self.assertEqual(len(a),30)
            self.assertEqual([x['answer'] for x in a],[x['answer'] for x in b])
if __name__=='__main__':unittest.main()
