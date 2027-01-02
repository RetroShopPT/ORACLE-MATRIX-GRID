import unittest
from unittest.mock import patch
import muse_glimmer as m

class Tests(unittest.TestCase):
    def test_guard(self):
        self.assertTrue(m.resource_ok(22,6000,50,1,True))
        for args in [(21.99,6000,50,1,True),(22,5799,50,1,True),(22,6000,68,1,True),(22,6000,50,20,True),(22,6000,50,1,False)]:
            self.assertFalse(m.resource_ok(*args))
    def test_answer(self):
        self.assertEqual(m.parse_answer({"choices":[{"finish_reason":"stop","message":{"content":"102","reasoning_content":"not returned"}}]}),"102")
        with self.assertRaises(ValueError):m.parse_answer({"choices":[{"finish_reason":"length","message":{"content":"102"}}]})
    def test_optin_and_caps(self):
        with self.assertRaises(ValueError):m.propose("test")
        with self.assertRaises(ValueError):m.propose("test",129,allow_local=True)
        with self.assertRaises(ValueError):m.propose("a"*4097,allow_local=True)
    def test_unqualified(self):
        with patch.object(m,"downloaded",return_value=True),patch.object(m,"qualified",return_value=False):
            self.assertEqual(m.propose("test",allow_local=True)["error"],"download_or_qualification_pending")
    def test_fixed_endpoint(self):
        with self.assertRaises(ValueError):m.http(443,"/v1/models")
        with self.assertRaises(ValueError):m.http(m.PORT,"/other")
    def test_status_not_ready(self):
        with patch.object(m,"downloaded",return_value=False):
            self.assertFalse(m.status()["qualified"])
            self.assertFalse(m.status()["admission_ready"])

if __name__=="__main__":unittest.main()
