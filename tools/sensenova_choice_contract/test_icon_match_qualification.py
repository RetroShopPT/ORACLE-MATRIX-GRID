import json,unittest,hashlib
import icon_match_qualification as q

class QualificationTests(unittest.TestCase):
    def test_frozen_unique_inputs_all_three_positions_and_negatives(self):
        cs=q.cases()
        self.assertEqual(len(cs),6)
        self.assertEqual(len({hashlib.sha256(c.request).hexdigest() for c in cs}),6)
        self.assertEqual([x.expected for x in cs],["left","middle","right","none","none","none"])
        self.assertEqual(q.manifest(),q.manifest())
    def test_independent_pixels(self):
        for c in q.cases():
            with self.subTest(case=c.name):
                self.assertEqual(q.baseline(c.rgb),c.expected)
                self.assertTrue(q.score(c)["baseline_correct"])
    def test_missing_pattern_fails_closed(self):
        self.assertIsNone(q.baseline(bytes((245,245,245))*(q.W*q.H)))
        with self.assertRaises(ValueError):q.baseline(b"")
    def test_contract_no_native_when_offline(self):
        self.assertNotIn("native_status",q.score(q.cases()[0]))
    def test_deferral_not_scored_as_wrong_or_correct(self):
        row=q.score(q.cases()[0],lambda raw:{"status":"deferred","lease_completed":False})
        self.assertIsNone(row["native_correct"])
        self.assertFalse(row["accepted"])
    def test_wrong_prediction_cannot_pass_even_with_confidence(self):
        def mock(raw):
            return {"status":"completed","lease_completed":True,"raw":json.dumps({"model":"SenseNova-Decision","usage":{"input_tokens":10,"output_tokens":1},"answers":{"match":{"type":"choice","choice":"right","probabilities":{"left":0,"middle":0,"right":1,"none":0},"confidence":1}}}).encode()}
        row=q.score(q.cases()[0],mock)
        self.assertTrue(row["contract_valid"])
        self.assertFalse(row["native_correct"])
        self.assertFalse(row["accepted"])
    def test_sparse_distribution(self):
        self.assertEqual(q.latency([3,1,2]),{"n":3,"p50_ms":2,"p95_nearest_rank_ms":3})
if __name__=="__main__":unittest.main()
