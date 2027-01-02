import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from verify_ollama_manifest import verify, MANIFEST, MODEL

def enc(x): return json.dumps(x, separators=(",", ":" )).encode()
def sha(x): return hashlib.sha256(x).hexdigest()

class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root/"blobs").mkdir()
        self.tag = self.root/"manifests/registry.ollama.ai/library/demo/8b"
        self.tag.parent.mkdir(parents=True)
        self.cfg = self.blob(b"config","application/vnd.docker.container.image.v1+json")
        self.weight = self.blob(b"synthetic model weights",MODEL)
        self.template = self.blob(b"template","application/vnd.ollama.image.template")
        self.inner = dict(schemaVersion=2,mediaType=MANIFEST,config=self.cfg,layers=[self.weight,self.template])
        self.inner_desc = self.blob(enc(self.inner),MANIFEST)
        self.digest = self.inner_desc["digest"][7:]
        self.outer = copy.deepcopy(self.inner)
        self.outer["layers"].append(self.inner_desc)
        self.tag.write_bytes(enc(self.outer))
    def path(self, d): return self.root/"blobs"/d["digest"].replace(":","-")
    def blob(self, content, media):
        d=dict(mediaType=media,digest="sha256:"+sha(content),size=len(content))
        self.path(d).write_bytes(content)
        return d
    def verify(self, guard=lambda:None):return verify(self.root,"demo","8b",self.digest,guard)
    def test_wrapped_and_naive_baseline(self):
        self.assertNotEqual(sha(self.tag.read_bytes()),self.digest)
        r=self.verify()
        self.assertEqual(r["model_revision"],self.digest)
        self.assertEqual(r["payload_blobs"],3)
        self.assertTrue(r["wrapped_manifest"])
    def test_direct_manifest(self):
        self.tag.write_bytes(enc(self.inner))
        self.assertFalse(self.verify()["wrapped_manifest"])
    def test_wrong_api_digest(self):
        self.digest="0"*64
        with self.assertRaises(ValueError):self.verify()
    def test_same_size_corrupt_weight(self):
        self.path(self.weight).write_bytes(b"x"*self.weight["size"])
        with self.assertRaisesRegex(ValueError,"SHA256"):self.verify()
    def test_missing_blob(self):
        self.path(self.template).unlink()
        with self.assertRaises(OSError):self.verify()
    def test_wrapper_disagreement(self):
        self.outer["layers"][1]=self.blob(b"replacement","application/vnd.ollama.image.template")
        self.tag.write_bytes(enc(self.outer))
        with self.assertRaisesRegex(ValueError,"disagree"):self.verify()
    def test_nested_manifest_corruption(self):
        self.path(self.inner_desc).write_bytes(b" "*self.inner_desc["size"])
        with self.assertRaisesRegex(ValueError,"SHA256"):self.verify()
    def test_path_escape(self):
        with self.assertRaises(ValueError):verify(self.root,"../demo","8b",self.digest,lambda:None)
    def test_guard_interrupt(self):
        calls=0
        def guard():
            nonlocal calls
            calls+=1
            if calls>=7:raise RuntimeError("deferred")
        with self.assertRaisesRegex(RuntimeError,"deferred"):self.verify(guard)
    def test_changed_tag(self):
        calls=0
        def guard():
            nonlocal calls
            calls+=1
            if calls==8:self.tag.write_bytes(enc(self.inner))
        with self.assertRaises(ValueError):self.verify(guard)
    def test_size_mismatch(self):
        self.path(self.weight).write_bytes(b"short")
        with self.assertRaisesRegex(ValueError,"size"):self.verify()
    def test_duplicate_keys(self):
        self.tag.write_bytes(b'{"schemaVersion":2,"schemaVersion":2}')
        with self.assertRaises(ValueError):self.verify()

if __name__=="__main__":unittest.main()
