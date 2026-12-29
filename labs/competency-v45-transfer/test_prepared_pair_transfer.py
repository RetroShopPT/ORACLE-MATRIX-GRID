import tempfile,unittest
from pathlib import Path
from base64 import b64encode
from prepared_native_pair import prepare_offline,run_prepared_pair
from prepared_pair_transfer import build_bundle,materialize_bundle
from resumable_overlap import decode,encode,digest

class PreparedTransferTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.root=Path(d.name);self.source=self.root/"source"
        self.manifest,self.msha=prepare_offline(self.source)
        self.bundle,self.bsha=build_bundle(self.source,self.manifest,self.msha)
    def materialize(self,destination,bundle=None,sha=None,manifest=None,msha=None):
        return materialize_bundle(destination,self.bundle if bundle is None else bundle,self.bsha if sha is None else sha,
                                  self.manifest if manifest is None else manifest,self.msha if msha is None else msha)
    def test_roundtrip_exact_same_pair(self):
        dest=self.root/"destination";r=self.materialize(dest)
        self.assertEqual((r["unique_blobs"],r["files"]),(9,18))
        direct=run_prepared_pair(self.source,self.manifest,self.msha,lambda:None)
        moved=run_prepared_pair(dest,self.manifest,self.msha,lambda:None)
        for label in direct:
            for k in ("summary","pin","tip","guard_calls"):
                self.assertEqual(direct[label][k],moved[label][k])
    def test_digest_and_file_corruption_rejected_before_writing(self):
        for i,changes in enumerate(({"sha":"0"*64},{"msha":"0"*64})):
            dest=self.root/str(i)
            with self.assertRaises(ValueError):self.materialize(dest,**changes)
            self.assertFalse(dest.exists())
        data=decode(self.bundle);key=next(iter(data["files"]));data["files"][key]=b64encode(b"tamper").decode()
        raw=encode(data);dest=self.root/"tamper"
        with self.assertRaises(ValueError):self.materialize(dest,bundle=raw,sha=digest(raw))
        self.assertFalse(dest.exists())
    def test_missing_and_traversal_rejected(self):
        for i,new_key in enumerate(("", "../outside")):
            data=decode(self.bundle);value=data["files"].pop(next(iter(data["files"])))
            if new_key:data["files"][new_key]=value
            raw=encode(data);dest=self.root/str(i)
            with self.assertRaises(ValueError):self.materialize(dest,bundle=raw,sha=digest(raw))
            self.assertFalse(dest.exists())
    def test_existing_destination_never_reused(self):
        dest=self.root/"partial";dest.mkdir();sentinel=dest/"existing";sentinel.write_text("unchanged")
        with self.assertRaises(FileExistsError):self.materialize(dest)
        self.assertEqual(list(dest.iterdir()),[sentinel]);self.assertEqual(sentinel.read_text(),"unchanged")
    def test_tamper_source_blocks_packaging(self):
        p=self.source/"candidate-journal/chunk-0006.json";p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaises(ValueError):build_bundle(self.source,self.manifest,self.msha)
