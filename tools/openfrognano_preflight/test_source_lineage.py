import copy
import unittest
from source_lineage import *

def fixture():
    rows = []
    for name, (size, alg, digest) in PINS.items():
        row = dict(rfilename=name, size=size)
        if alg == "sha256":
            row["lfs"] = dict(size=size, sha256=digest)
        else:
            row["blobId"] = digest
        rows.append(row)
    return [dict(id=SOURCE, sha=rev, cardData={"license":"apache-2.0"},
                 config={"architectures":["Qwen3_5ForConditionalGeneration"]},
                 siblings=copy.deepcopy(rows)) for rev in REVISIONS]

def baseline(docs):
    # Deliberately weak comparator: repository and shard names/sizes alone.
    try:
        for doc, rev in zip(docs, REVISIONS):
            if doc["id"] != SOURCE or doc["sha"] != rev:
                return False
            for name in ("model-00001-of-00002.safetensors","model-00002-of-00002.safetensors"):
                if not any(r["rfilename"] == name and r["size"] == PINS[name][0] for r in doc["siblings"]):
                    return False
        return len(docs) == len(REVISIONS)
    except (KeyError, TypeError):
        return False

def cases():
    yield "valid", True, fixture()
    x=fixture(); x[0]["cardData"]={}; yield "historical card absent", True, x
    x=fixture(); x[0]["siblings"].append({"rfilename":"README.md"}); yield "docs change", True, x
    x=fixture(); x.reverse(); yield "revision order", False, x
    x=fixture(); x.pop(); yield "missing revision", False, x
    for i,name in enumerate(PINS):
        x=fixture(); x[1]["siblings"][i]["size"]+=1; yield f"size {name}", False, x
        x=fixture(); r=x[0]["siblings"][i]
        if "lfs" in r: r["lfs"]["sha256"]="0"*64
        else: r["blobId"]="0"*40
        yield f"digest {name}", False, x
    x=fixture(); x[-1]["cardData"]["license"]="unknown"; yield "license", False, x
    x=fixture(); x[-1]["config"]["architectures"]=["Other"]; yield "architecture", False, x
    x=fixture(); x[0]["siblings"].append(copy.deepcopy(x[0]["siblings"][0])); yield "duplicate", False, x
    x=fixture(); x[0]["siblings"].append({"rfilename":"modeling.py","size":1}); yield "unexpected executable", False, x
    x=fixture(); x[0]["siblings"].pop(); yield "missing tokenizer vocab", False, x
    x=fixture(); x[0]["siblings"][0]["size"]=float(x[0]["siblings"][0]["size"]); yield "noninteger size", False, x
    x=fixture(); x[0]["siblings"][4]["lfs"]["size"]-=1; yield "lfs size", False, x
    x=fixture(); x[1]["siblings"][0]["lfs"]={}; yield "unexpected lfs", False, x
    x=fixture(); x[2]["id"]="Other/OpenFrogNano-4B"; yield "identity", False, x

class LineageTest(unittest.TestCase):
    def test_compare(self):
        old=new=total=0
        for name,expected,docs in cases():
            with self.subTest(case=name):
                a=baseline(docs)
                try: qualify_history(docs); b=True
                except ValueError: b=False
                old+=a==expected; new+=b==expected; total+=1
                self.assertEqual(b,expected)
        print(f"baseline={old}/{total}; candidate={new}/{total}")
    def test_history_does_not_authorize_community(self):
        result=qualify_history(fixture())
        self.assertEqual(result["source_input_metadata_pins_matched"],36)
        self.assertFalse(result["community_derivation_verified"])
        self.assertFalse(result["community_download_clearance"])
        self.assertFalse(result["source_files_locally_verified"])
        self.assertFalse(result["inference_approved"])

if __name__ == "__main__":
    unittest.main()
