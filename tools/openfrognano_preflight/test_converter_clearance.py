import json
import unittest
from converter_clearance import (coordinates, query_payload, parse_osv, declared_license,
    decision, qualify, h, TORCH_FILE, TORCH_SHA)

def row(name="example", version="1.0", metadata=b"Name: example\nVersion: 1.0\nLicense-Expression: MIT\n\n"):
    f=f"{name}-{version}-py3-none-any.whl"
    return dict(name=name,version=version, filename=f,url="https://files.pythonhosted.org/"+f,
                sha256="a"*64,metadata_sha256=h(metadata))

class ClearanceTests(unittest.TestCase):
    def test_cpu_version_queries(self):
        r=dict(name="torch",version="2.11.0+cpu",filename=TORCH_FILE,
               url="https://download-r2.pytorch.org/whl/cpu/"+TORCH_FILE.replace("+","%2B"),
               sha256=TORCH_SHA,metadata_sha256="b"*64)
        self.assertEqual(coordinates([r]),[("torch","2.11.0+cpu"),("torch","2.11.0")])
        self.assertEqual(query_payload(coordinates([r]))["queries"][1]["version"],"2.11.0")
        for changed in (dict(r,sha256="b"*64),dict(r,url="https://files.pythonhosted.org/"+TORCH_FILE)):
            with self.assertRaises(ValueError): coordinates([changed])
    def test_coordinates_reject(self):
        r=row()
        for bad in (dict(r,url="https://files.pythonhosted.org.evil/"+r["filename"]),
                    dict(r,metadata_sha256="x"*64),dict(r,version="garbage"),dict(r,filename="other.whl")):
            with self.assertRaises(ValueError): coordinates([bad])
        with self.assertRaises(ValueError): coordinates([r,r])
    def test_osv_empty_and_present(self):
        c=[("a","1"),("b","2")]
        raw=json.dumps({"results":[{},{"vulns":[{"id":"GHSA-x","modified":"x"},{"id":"GHSA-x"}]}]}).encode()
        self.assertEqual(parse_osv(raw,c),{c[0]:[],c[1]:["GHSA-x"]})
    def test_osv_incomplete_fail_closed(self):
        for result in ({},{"results":[]},{"results":[{"next_page_token":"x"}]},
                       {"results":[{"vulns":[{"id":""}]}]},{"results":[{"error":"unavailable"}]},
                       {"results":[{"vulns":None}]}):
            with self.assertRaises(ValueError): parse_osv(json.dumps(result).encode(),[("a","1")])
    def test_metadata_hash_identity_and_license(self):
        raw=b"Name: example\nVersion: 1.0\nLicense-Expression: MIT\nLicense-File: LICENSE\n\n"
        self.assertEqual(declared_license(raw,row(metadata=raw))["status"],"recognized_declaration")
        for bad in (dict(row(metadata=raw),version="2.0"),dict(row(metadata=raw),name="other"),
                    dict(row(metadata=raw),metadata_sha256="f"*64)):
            with self.assertRaises(ValueError): declared_license(raw,bad)
    def test_license_policy(self):
        header=b"Name: example\nVersion: 1.0\n"
        for fields,expected in [
            (b"License: MIT\n","recognized_declaration"),
            (b"License-Expression: MIT OR GPL-3.0-only\n","expression_review_required"),
            (b"License-Expression: MIT\nClassifier: License :: OSI Approved :: BSD License\n","ambiguous"),
            (b"Classifier: License :: OSI Approved :: BSD License\n","review_required"),
            (b"License: BSD-3-Clause\nClassifier: License :: OSI Approved :: BSD License\n","ambiguous"),
            (b"License-Expression: BSD-3-Clause\nClassifier: License :: OSI Approved :: BSD License\n","recognized_declaration"),
            (b"License-Expression: GPL-3.0-only\n","expression_review_required"),
            (b"","review_required")]:
            raw=header+fields+b"\n"
            self.assertEqual(declared_license(raw,row(metadata=raw))["status"],expected)
    def test_baseline_vs_strict(self):
        # Name/version/digest availability alone admits every fixture. The
        # oracle labels describe admission to verification, not legal clearance.
        fixtures=[
            ("recognized_declaration",[],True,True,True),
            ("recognized_declaration",["GHSA-test"],True,True,False),
            ("recognized_declaration",[],False,True,False),
            ("recognized_declaration",[],True,False,False),
            ("ambiguous",[],True,True,False),
            ("expression_review_required",[],True,True,False),
            ("review_required",[],True,True,False)]
        base=sum(expected for *_,expected in fixtures)
        strict=sum((decision(*args)=="eligible_for_artifact_verification")==expected for *args,expected in fixtures)
        self.assertEqual((base,strict,len(fixtures)),(1,7,7))
    def test_end_to_end_and_block_unknown(self):
        raw=b"Name: example\nVersion: 1.0\nLicense-Expression: MIT\n\n"
        pins=[row(metadata=raw)]
        fetch=lambda url,lim: raw
        good=qualify(pins,fetch,lambda coords:({coords[0]:[]},"a"*64))
        self.assertEqual(good["rows"][0]["decision"],"eligible_for_artifact_verification")
        self.assertFalse(good["wheel_download_authorized"])
        def failed(c): raise OSError("timeout")
        self.assertEqual(qualify(pins,fetch,failed)["rows"][0]["decision"],"blocked_advisory_unknown")
        self.assertEqual(qualify(pins,lambda u,l:b"changed",lambda c:({c[0]:[]},"a"*64))["rows"][0]["decision"],"blocked_metadata")
        self.assertEqual(qualify(pins,fetch,lambda c:({c[0]:["CVE-test"]},"a"*64))["rows"][0]["decision"],"blocked_advisory_review")

if __name__=="__main__": unittest.main()
