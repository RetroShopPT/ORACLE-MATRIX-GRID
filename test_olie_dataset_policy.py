import copy,unittest
from target_curriculum import curriculum
from olie_dataset_policy import from_curriculum,audit,classify
class DatasetPolicyTests(unittest.TestCase):
    def baseline(self):
        train,hold=curriculum(20804)
        return from_curriculum(train,hold)
    def test_synthetic_baseline(self):
        m=audit(self.baseline())
        self.assertEqual(m['total'],28)
        self.assertEqual(m['by_split'],{'train':16,'validation':12,'test':0})
        self.assertEqual(m['status'],'validated_synthetic_manifest')
    def test_no_external_or_private_auto_ingestion(self):
        row=self.baseline()[0]
        for kind in ('project_verified','external_approved'):
            x={**row,'source_kind':kind,'license':'Apache-2.0'}
            self.assertTrue(classify(x).startswith('rejected_'))
    def test_prevent_secrets(self):
        x=copy.deepcopy(self.baseline()[0]);x['prompt']+=' ghp_'+'a'*36
        self.assertEqual(classify(x),'rejected_sensitive')
        x['prompt']='password = supersecretpassword'
        self.assertEqual(classify(x),'rejected_sensitive')
    def test_prevent_duplicate_and_split_leakage(self):
        data=self.baseline()
        self.assertEqual(audit(data+[data[0]])['status'],'rejected_dataset')
        leak=copy.deepcopy(data[0]);leak['split']='test';leak['prompt']='different wording same spec'
        result=audit(data+[leak]);self.assertEqual(result['status'],'rejected_dataset')
        self.assertGreater(result['findings']['rejected_split_leakage'],0)
    def test_reject_incorrect_and_malformed(self):
        x=copy.deepcopy(self.baseline()[0]);x['answer']='eor w0, w0, w1'
        self.assertEqual(classify(x),'rejected_incorrect_answer')
        x.pop('source_ref');self.assertEqual(classify(x),'rejected_schema')
