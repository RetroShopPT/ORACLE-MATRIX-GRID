import copy
import hashlib
import unittest
from matrix_grid import ProtocolError,sign,verify,handle,inventory,self_test
SECRET=b"local-test-secret-only-not-persisted-32bytes"
TASK={"kind":"sha256_text","payload":{"text":"public synthetic"},"data_class":"public_synthetic"}
class MatrixGridProtocolTests(unittest.TestCase):
    def envelope(self):return sign(SECRET,"mac-primary",TASK,now=100000,nonce="ab"*16)
    def test_roundtrip(self):
        seen=set();r=handle(SECRET,self.envelope(),"mac-primary",seen,now=100001)
        self.assertEqual(r['result']['sha256'],hashlib.sha256(b'public synthetic').hexdigest())
        self.assertFalse(r['remote_execution']);self.assertEqual(len(seen),1)
    def test_tampering_and_wrong_node(self):
        for field,value in (("node","win-node"),("expires_at",100400),("nonce","ef"*16)):
            e=self.envelope();e[field]=value
            with self.assertRaises(ProtocolError):verify(SECRET,e,"mac-primary",set(),now=100001)
        with self.assertRaises(ProtocolError):verify(b'wrong-secret-wrong-secret-1234567',self.envelope(),"mac-primary",set(),now=100001)
    def test_replay_expiry_future(self):
        seen=set();e=self.envelope();verify(SECRET,e,"mac-primary",seen,now=100010)
        with self.assertRaisesRegex(ProtocolError,"replayed"):verify(SECRET,e,"mac-primary",seen,now=100011)
        with self.assertRaisesRegex(ProtocolError,"expired"):verify(SECRET,e,"mac-primary",set(),now=100100)
        with self.assertRaisesRegex(ProtocolError,"future"):verify(SECRET,e,"mac-primary",set(),now=99800)
    def test_fail_closed_and_no_command_execution(self):
        for task in ({"kind":"shell","payload":{"command":"rm -rf /"},"data_class":"public_synthetic"},
                     {"kind":"sha256_text","payload":{"text":"private"},"data_class":"private"},
                     {"kind":"xor_digest","payload":{"count":True},"data_class":"public_synthetic"},
                     {"kind":"xor_digest","payload":{"count":65537},"data_class":"public_synthetic"},
                     {"kind":"sha256_text","payload":{"text":"ok","command":"exec"},"data_class":"public_synthetic"}):
            with self.assertRaises(ProtocolError):sign(SECRET,"mac-primary",task,now=100000)
        with self.assertRaises(ProtocolError):sign(b'abc',"mac-primary",TASK)
    def test_capability_honesty(self):
        info=inventory();self.assertIsNone(info['cuda_available']);self.assertFalse(info['network_enabled'])
        self.assertFalse(self_test()['has_remote_transport'])
    def test_replay_capacity_and_unknown_properties(self):
        seen={str(x) for x in range(1024)}
        with self.assertRaises(ProtocolError):verify(SECRET,self.envelope(),"mac-primary",seen,now=100001)
        modified=self.envelope();modified['unexpected']='no'
        with self.assertRaises(ProtocolError):verify(SECRET,modified,"mac-primary",set(),now=100001)
