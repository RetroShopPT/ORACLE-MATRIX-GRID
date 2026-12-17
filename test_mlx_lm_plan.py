import unittest
from unittest.mock import patch
from pip._vendor.packaging.tags import Tag
import mlx_lm_plan as p
class PlanTests(unittest.TestCase):
    def test_select_wheel(self):
        files=[{'filename':'foo-1.0-cp314-cp314-macosx_14_0_arm64.whl','size':1},{'filename':'foo-1.0-py3-none-any.whl','size':9},{'filename':'foo-1.0-py3-none-any.whl','size':2,'yanked':True}]
        self.assertEqual(p.choose_wheel(files,{Tag('py3','none','any')})['size'],9)
    def test_markers(self):
        self.assertIsNone(p.active_requirement('foo; extra == "train"',[]))
        self.assertEqual(p.active_requirement('foo; extra == "train"',['train']).name,'foo')
    def test_model_metadata(self):
        out=p.model_metadata('a/b',lambda url:{'sha':'abc','cardData':{'license':'apache-2.0'},'siblings':[{'rfilename':'model.safetensors','size':21},{'rfilename':'config.json','size':3},{'rfilename':'README.md','size':99}]})
        self.assertEqual((out['bytes'],out['weights_bytes']),(24,21))
    def test_missing_size(self):
        out=p.model_metadata('a/b',lambda url:{'siblings':[{'rfilename':'model.safetensors'}]})
        self.assertIsNone(out['bytes'])
    def test_graph_conflict(self):
        def get(url):
            n=url.split('/')[-3] if url.endswith('/'+p.VERSION+'/json') else url.split('/')[-2]
            version=p.VERSION if n=='mlx-lm' else '1.0'
            deps=['foo>=2'] if n=='mlx-lm' else []
            return {'info':{'version':version,'requires_dist':deps},'urls':[{'filename':n.replace('-','_')+'-'+version+'-py3-none-any.whl','size':12,'digests':{'sha256':'0'*64}}]}
        with patch.object(p,'core_status',return_value={'runtime_installed':False}):
            d=p.resolve(get,{Tag('py3','none','any')})
        self.assertFalse(d['complete_candidate'])
        self.assertIn('foo: version constraint >=2',d['conflicts'])
