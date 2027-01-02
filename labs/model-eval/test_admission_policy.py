import unittest
from dataclasses import replace
from admission_policy import Evidence, Capacity, recommend

SHA='a'*64
E=Evidence('example','pinned','linux-01','numeric',SHA,'direct',24,24,24,500,700,400,0,True)
C=Capacity('linux-01',True,True,False,True,True,True,500,0)
KW=dict(scope='numeric',suite_sha=SHA,route='direct',min_correct=.95,min_total=24)

class PolicyTests(unittest.TestCase):
    def choose(self, evidence=(E,), capacities=None, **kw):
        return recommend(evidence, {'linux-01':C} if capacities is None else capacities, **(KW|kw))

    def test_exact_already_verified(self):
        self.assertEqual(self.choose((),{},exact_tool_verified=True),('verified_tool',None))
        self.assertEqual(self.choose((),{},exact_tool_verified=1),('defer',None))

    def test_valid(self):
        self.assertEqual(self.choose(),('recommend',E))

    def test_wrong_and_incomplete_never_win(self):
        for bad in [replace(E,correct=0,p50_ms=1,p95_ms=2),replace(E,complete=23,correct=23)]:
            self.assertEqual(self.choose((bad,)),('defer',None))
            self.assertEqual(self.choose((bad,E)),('recommend',E))

    def test_scope_and_path(self):
        for bad in [replace(E,scope='other'),replace(E,suite_sha='b'*64),replace(E,route='assisted'),replace(E,independent=False),replace(E,total=23,correct=23,complete=23)]:
            self.assertEqual(self.choose((bad,)),('defer',None))

    def test_resource_unknown_or_unavailable(self):
        for bad in [replace(C,lease=False),replace(C,fresh=False),replace(C,paused=True),replace(C,idle=False),replace(C,thermal_ok=False),replace(C,ram_margin_mib=399),replace(C,ram_margin_mib=None)]:
            self.assertEqual(self.choose(capacities={'linux-01':bad}),('defer',None))

    def test_mac_requires_mains(self):
        e=replace(E,node='mac')
        c=replace(C,node='mac',mains=False)
        self.assertEqual(self.choose((e,),{'mac':c}),('defer',None))
        self.assertEqual(self.choose((e,),{'mac':replace(c,mains=True)}),('recommend',e))

    def test_interactive_windows_only(self):
        self.assertEqual(self.choose(interactive=True),('defer',None))
        e=replace(E,node='windows-01')
        c=replace(C,node='windows-01',idle=False)
        self.assertEqual(self.choose((e,),{'windows-01':c},interactive=True),('recommend',e))

    def test_gpu_memory(self):
        e=replace(E,peak_vram_mib=800)
        self.assertEqual(self.choose((e,)),('defer',None))
        self.assertEqual(self.choose((e,),{'linux-01':replace(C,vram_margin_mib=900)}),('recommend',e))

    def test_ranking(self):
        quicker=replace(E,model='fast-but-wrong',correct=23,p50_ms=1,p95_ms=2)
        self.assertEqual(self.choose((quicker,E)),('recommend',E))
        better_tail=replace(E,model='tail',p50_ms=600,p95_ms=650)
        self.assertEqual(self.choose((better_tail,E)),('recommend',better_tail))

    def test_bad_measurements(self):
        for bad in [replace(E,p95_ms=float('nan')),replace(E,p50_ms=-1),replace(E,p95_ms=1),replace(E,total=True),replace(E,correct=25),replace(E,peak_ram_mib=None),replace(E,revision='')]:
            self.assertEqual(self.choose((bad,)),('defer',None))
        with self.assertRaises(ValueError):
            self.choose(min_total=0)

if __name__=='__main__':
    unittest.main()
