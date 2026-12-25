"""Synthetic metadata negatives; not model or training evaluation."""
import copy
import json
import unittest
from preflight import *

def fixture():
    hf = lambda name, rev: {"id":name,"sha":rev,"cardData":{"license":"apache-2.0"}}
    s, q, d = hf(SOURCE,SOURCE_REV), hf(QUANT,QUANT_REV), hf(DATASET,DATASET_REV)
    s["config"]={"architectures":["Qwen3_5ForConditionalGeneration"]}
    q["cardData"]["base_model"]=SOURCE
    q["gguf"]={"architecture":"qwen35"}
    n,z,h=MODEL
    q["siblings"]=[{"rfilename":n,"size":z,"lfs":{"size":z,"sha256":h}}]
    r={"tag_name":TAG,"draft":False,"prerelease":True,"assets":[
        {"name":n,"size":z,"digest":"sha256:"+h,
         "browser_download_url":f"https://github.com/ggml-org/llama.cpp/releases/download/{TAG}/{n}"}
        for n,z,h in ASSETS]}
    stable={"tag_name":STABLE_TAG,"draft":False,"prerelease":False,"assets":[
        {"name":"nightly-tag.txt","size":7,"digest":"sha256:"+POINTER_SHA,
         "browser_download_url":f"https://github.com/ggml-org/llama.cpp/releases/download/{STABLE_TAG}/nightly-tag.txt"}]}
    minimum={"status":"ahead","ahead_by":399,"behind_by":0,
             "base_commit":{"sha":MIN_COMMIT},"merge_base_commit":{"sha":MIN_COMMIT}}
    identical={"status":"identical","ahead_by":0,"behind_by":0,
               "base_commit":{"sha":STABLE_COMMIT},"merge_base_commit":{"sha":STABLE_COMMIT}}
    return [s,q,d,r,stable,minimum,identical,(TAG+"\n").encode()]

def baseline(s,q,d,r,*_):
    # Explicit experimental comparator, not an existing deployed implementation.
    return any(x.get("rfilename")==MODEL[0] and x.get("size")==MODEL[1]
               for x in q.get("siblings",[])) and all(any(
        x.get("name")==n and x.get("size")==z for x in r.get("assets",[]))
        for n,z,h in ASSETS)

def cases():
    yield "valid", fixture(), True
    changes = [
        ("other_source",0,("id",),"other/Model"),
        ("source_revision",0,("sha",),"0"*40),
        ("source_arch",0,("config","architectures"),["Other"]),
        ("quant_revision",1,("sha",),"0"*40),
        ("quant_license",1,("cardData","license"),"unknown"),
        ("quant_origin",1,("cardData","base_model"),"other/Model"),
        ("gguf_arch",1,("gguf","architecture"),"llama"),
        ("model_hash",1,("siblings",0,"lfs","sha256"),"0"*64),
        ("model_lfs_size",1,("siblings",0,"lfs","size"),0),
        ("model_size",1,("siblings",0,"size"),1),
        ("dataset_revision",2,("sha",),"0"*40),
        ("dataset_license",2,("cardData","license"),"unknown"),
        ("runtime_tag",3,("tag_name",),"b1"),
        ("runtime_draft",3,("draft",),True),
        ("runtime_prerelease_flag",3,("prerelease",),False),
        ("stable_prerelease",4,("prerelease",),True),
        ("stable_pointer_hash",4,("assets",0,"digest"),"sha256:"+"0"*64),
        ("minimum_behind",5,("behind_by",),1),
        ("minimum_wrong_base",5,("merge_base_commit","sha"),"0"*40),
        ("stable_different_commit",6,("base_commit","sha"),"0"*40),
        ("runtime_hash",3,("assets",0,"digest"),"sha256:"+"0"*64),
        ("runtime_url",3,("assets",0,"browser_download_url"),"https://example.invalid/x"),
        ("runtime_size",3,("assets",1,"size"),1),
    ]
    for name,i,path,val in changes:
        docs=fixture()
        p=docs[i]
        for k in path[:-1]: p=p[k]
        p[path[-1]]=val
        yield name,docs,False
    docs=fixture()
    docs[1]["siblings"].append(copy.deepcopy(docs[1]["siblings"][0]))
    yield "duplicate_model", docs,False
    docs=fixture()
    docs[3]["assets"].append(copy.deepcopy(docs[3]["assets"][0]))
    yield "duplicate_runtime",docs,False
    docs=fixture()
    docs[7]=b"b13369\n"
    yield "changed_pointer_bytes",docs,False

def candidate(*docs):
    try:
        out=qualify(*docs)
        assert not out["artifacts_verified"] and not out["inference_approved"]
        return True
    except (ValueError,TypeError,KeyError,AttributeError):
        return False

class Tests(unittest.TestCase):
    def test_comparison(self):
        suite=list(cases())
        b=c=0
        for name,docs,expected in suite:
            with self.subTest(name=name):
                b += baseline(*docs)==expected
                actual=candidate(*docs)
                c += actual==expected
                self.assertEqual(actual,expected)
        print(json.dumps({"cases":len(suite),"baseline_correct":b,"candidate_correct":c}))
    def test_positive_no_admission(self):
        out=qualify(*fixture())
        self.assertFalse(out["dataset_admitted"])
        self.assertFalse(out["runtime_executed"])
        self.assertFalse(out["upstream_derivation_revision_verified"])
    def test_duplicate_json(self):
        with self.assertRaises(ValueError):
            json.loads('{"x":1,"x":2}',object_pairs_hook=no_duplicate_keys)
    def test_float_size(self):
        docs=fixture()
        docs[1]["siblings"][0]["size"]=float(MODEL[1])
        self.assertFalse(candidate(*docs))

if __name__=="__main__":
    unittest.main()
