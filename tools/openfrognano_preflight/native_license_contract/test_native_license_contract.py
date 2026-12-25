import copy
import email
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from native_license_contract import (alias_identity, expression_and_files, numpy_contract,
    parse_metadata, read_evidence, regex_sources, run, source_blob, validate_files)

ROOT=Path(__file__).parent
RAW=(ROOT/"native-evidence.json").read_bytes()
E=read_evidence(RAW)
FIXTURES=(ROOT/"source-witness").is_dir() and (ROOT/"sidecars").is_dir()

def message(expr="MIT AND Apache-2.0", files=("LICENSE","third_party/LICENSE")):
    m=email.message.Message()
    m["License-Expression"]=expr
    for f in files: m["License-File"]=f
    return m

class Contract(unittest.TestCase):
    def test_exact_native_contract(self):
        if not FIXTURES: self.skipTest("obtain pinned witnesses and sidecars")
        r=run(ROOT)
        self.assertEqual((r["source_contracts_completed"],r["torch_license_files_declared"],r["regex_license_files_declared"]),(3,62,1))
        self.assertIn("GCC runtime library",r["numpy_named_notices"])
        self.assertTrue(r["mpmath_repository_identity_verified"])
        self.assertFalse(r["wheel_download_authorized"])
        self.assertFalse(r["artifact_contents_verified"])

    def test_evidence_digest(self):
        with self.assertRaisesRegex(ValueError,"evidence_digest"): read_evidence(RAW+b" ")

    def test_alias_exact_identity(self):
        self.assertTrue(alias_identity(E["alias"]))
        wrong=dict(E["alias"],canonical_repo_id="99999")
        with self.assertRaisesRegex(ValueError,"repo_alias_identity"): alias_identity(wrong)

    def test_compound_and_files(self):
        proj={"license":"MIT AND Apache-2.0","license-files":["LICENSE","third_party/LICENSE"]}
        self.assertEqual(expression_and_files(message(),proj),2)
        for expr in ("MIT","MIT OR Apache-2.0","Apache-2.0"):
            with self.subTest(expr=expr),self.assertRaisesRegex(ValueError,"license_expression_mismatch"):
                expression_and_files(message(expr),proj)

    def test_missing_and_extra_notices(self):
        proj={"license":"MIT AND Apache-2.0","license-files":["LICENSE","third_party/LICENSE"]}
        for files in (("LICENSE",),("LICENSE","third_party/LICENSE","EXTRA")):
            with self.subTest(files=files),self.assertRaisesRegex(ValueError,"license_files_mismatch"):
                expression_and_files(message(files=files),proj)

    def test_filename_safety(self):
        for files in (["LICENSE","license"],["../LICENSE"],["/LICENSE"],["C:/LICENSE"],["foo\\LICENSE"],["foo//LICENSE"],["foo/./LICENSE"],[]):
            with self.subTest(files=files),self.assertRaises(ValueError): validate_files(files)

    def test_duplicate_expression(self):
        proj={"license":"MIT AND Apache-2.0","license-files":["LICENSE","third_party/LICENSE"]}
        m=message()
        m["License-Expression"]="MIT"
        with self.assertRaisesRegex(ValueError,"header:License-Expression"): expression_and_files(m,proj)

    def test_metadata_identity(self):
        raw=b"Name: numpy\nVersion: 1.0\n\n"
        pin={"name":"numpy","version":"1.0","metadata_sha256":hashlib.sha256(raw).hexdigest()}
        parse_metadata(raw,pin)
        with self.assertRaisesRegex(ValueError,"metadata_digest"): parse_metadata(raw+b"x",pin)
        with self.assertRaisesRegex(ValueError,"metadata_identity"): parse_metadata(raw,dict(pin,version="1.1"))

    def test_source_digest(self):
        with self.assertRaisesRegex(ValueError,"source_sha"): source_blob(b"x",E["sources"][0])

    def test_numpy_root_only_rejected(self):
        m=email.message.Message()
        m["License"]="root"
        with self.assertRaisesRegex(ValueError,"numpy_full_notice_mismatch"):
            numpy_contract(m,{"numpy":"root","numpy-bundled":"bundled","numpy-win":"windows"})

    def test_regex_source_list(self):
        self.assertEqual(regex_sources("Extension('regex._regex',['src/_regex.c','src/_regex_unicode.c'])"),["src/_regex.c","src/_regex_unicode.c"])
        with self.assertRaisesRegex(ValueError,"regex_source_list"):
            regex_sources("Extension('regex._regex',['foreign.c'])")

    def test_lock_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json";p.write_text("{}")
            with self.assertRaisesRegex(ValueError,"alternative_report_digest"): run(ROOT,p)

if __name__=="__main__":
    unittest.main()
