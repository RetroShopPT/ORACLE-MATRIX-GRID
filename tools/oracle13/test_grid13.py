import grid13 as g,unittest,tempfile
from pathlib import Path
class Tests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        g.DB=Path(d.name)/'grid.db'
        self.nodes={'one':('https://one',['ccr']),'two':('https://two',['ccr'])}
    def send(self,url,msg,timeout):return dict(msg,count=768,failed=0,state='done')
    def test_nodes(self):
        a=g.batch('ccr',self.send,self.nodes)
        self.assertEqual(a['parts'].count('windows-01'),2)
        self.assertEqual(len(set(a['parts'])),3)
        self.assertEqual(a['count'],3072)
        self.assertEqual(g.status()[0]['job'],a['job'])
    def test_battery(self):
        def battery(url,m,timeout):return dict(m,state='windows_preferred')
        a=g.batch('ccr',battery,self.nodes)
        self.assertEqual(a['parts'],['windows-01']*4)
    def test_rescue(self):
        def fail(k,i):raise OSError()
        def rescue(url,m,timeout):
            if m['kind']=='rescue_ccr':return dict(m,kind='ccr',count=768,failed=0,state='done')
            return dict(m,state='windows_preferred')
        self.assertNotIn('windows-01',g.batch('ccr',rescue,self.nodes,fail)['parts'])
    def test_invalid(self):
        with self.assertRaises(ValueError):g.batch('shell',self.send,self.nodes)
    def test_reassign(self):
        a=g.batch('ccr',lambda *a,**k:{'job':'wrong'},self.nodes)
        self.assertEqual(a['parts'],['windows-01']*4)
        self.assertEqual(g.batch('ccr',self.send,self.nodes)['parts'],a['parts'])
    def test_capability(self):
        self.assertEqual(g.batch('agnus',self.send,self.nodes)['parts'],['windows-01']*4)
    def test_failures_visible(self):
        self.assertEqual(g.batch('ccr',lambda u,m,timeout:dict(m,count=768,failed=1,state='done'),self.nodes)['failed'],2)
if __name__=='__main__':unittest.main()
