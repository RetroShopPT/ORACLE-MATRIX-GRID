import unittest
from mlx_neural import validate
from neural_engine import train, initialize
class NeuralTests(unittest.TestCase):
    def test_independent_validation(self):
        r=train(); proof=validate({'weights':r['weights'],'epochs':500,'fit_ms':1,'device':'fixture'})
        self.assertEqual(proof['status'],'validated');self.assertEqual(proof['domain_correct'],16)
    def test_untrained_rejected(self):
        proof=validate({'weights':initialize(),'epochs':0,'fit_ms':0,'device':'fixture'})
        self.assertEqual(proof['status'],'candidate_rejected')
