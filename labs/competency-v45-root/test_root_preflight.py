"""Synthetic provenance cases. No model or evaluation data."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from root_preflight import identify, FILES

SCOPE={"domain":"arm64","evaluation_scope":"v45_translate","model":"fixture","revision":"r1",
       "curriculum_generation":45,"bank_sha256":"a"*64}
ROOT, HEAD="continuous-000001","continuous-000002"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,row):p.write_text(json.dumps(row,sort_keys=True),encoding="utf-8")
def record(runs,name,shard,parent=None):
    p=runs/name;p.mkdir();a=p/"adapter";a.mkdir()
    for f in FILES:(a/f).write_bytes((name+f).encode())
    row=dict(SCOPE,accepted_experimental=True,adapter_saved=True,promoted=False,
       prior_experimental=parent is not None,practice_replay_ids=[],continuous_shard=shard,
       train=80,train_shards=[shard],train_presentations=80,epochs=1,
       batch_split_sha256={k:c*64 for k,c in zip(("train","validation","test"),"bcd")},
       lineage={"schema":1,"mode":"inherited" if parent else "fresh","parent":parent,
                "artifacts":{f:sha(a/f) for f in FILES}})
    write(p/"report.json",row);return row

def make(runs,case):
    p=record(runs,ROOT,1)
    if case=="wrong_model":p["model"]="other"
    if case=="wrong_task":p["evaluation_scope"]="other"
    if case=="promoted":p["promoted"]=True
    if case=="unsaved":p["adapter_saved"]=False
    if case=="replay":p["practice_replay_ids"]=["synthetic"]
    if case=="duplicate_shard":p["continuous_shard"]=2;p["train_shards"]=[2]
    if case=="same_split":p["batch_split_sha256"]["train"]=p["batch_split_sha256"]["test"]
    if case=="extra_train":p["train_presentations"]=160
    if case=="legacy_root":p.pop("lineage")
    if case=="legacy_parent":p.pop("lineage");p["prior_experimental"]=True
    write(runs/ROOT/"report.json",p)
    a=runs/ROOT/"adapter"
    parent={"run":ROOT,"report_sha256":sha(runs/ROOT/"report.json"),"artifacts":{f:sha(a/f) for f in FILES}}
    c=record(runs,HEAD,2,parent)
    if case=="parent_hash":c["lineage"]["parent"]["report_sha256"]="f"*64
    if case=="bad_mode":c["lineage"]["mode"]="fresh"
    write(runs/HEAD/"report.json",c)
    pin=sha(runs/HEAD/"report.json")
    if case=="head_pin":pin="e"*64
    if case=="changed_artifact":(a/FILES[1]).write_bytes(b"changed")
    if case=="missing_artifact":(a/FILES[1]).unlink()
    if case=="fresh":return ROOT,sha(runs/ROOT/"report.json")
    return HEAD,pin

CASES={"valid_chain":True,"fresh":True,"wrong_model":False,"wrong_task":False,"promoted":False,
       "unsaved":False,"replay":False,"duplicate_shard":False,"same_split":False,"extra_train":False,
       "legacy_root":False,"legacy_parent":False,"parent_hash":False,"bad_mode":False,
       "head_pin":False,"changed_artifact":False,"missing_artifact":False}

class TestPreflight(unittest.TestCase):
    def test_cases(self):
        for case,expected in CASES.items():
            with self.subTest(case=case),tempfile.TemporaryDirectory() as d:
                r=Path(d);run,pin=make(r,case);got=identify(r,run,pin,SCOPE)
                self.assertEqual(got["status"]=="verified_artifact_lineage",expected)
                self.assertFalse(got["independence_verified"])
                self.assertFalse(got["training"])
    def test_bad_arguments(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);run,pin=make(r,"valid_chain")
            for name,expected,scope in [("../escape",pin,SCOPE),(run,"",SCOPE),(run,pin,{}),(run,pin,dict(SCOPE,domain="m68k"))]:
                self.assertEqual(identify(r,name,expected,scope)["status"],"blocked")
    def test_report_budget(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);run,pin=make(r,"fresh")
            p=r/run/"report.json";p.write_bytes(b" "* (1024*1024+1))
            self.assertEqual(identify(r,run,sha(p),SCOPE)["reason"],"report_budget")
    def test_no_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);run,pin=make(r,"valid_chain")
            before={p.relative_to(r):sha(p) for p in r.rglob("*") if p.is_file()}
            identify(r,run,pin,SCOPE)
            self.assertEqual(before,{p.relative_to(r):sha(p) for p in r.rglob("*") if p.is_file()})

if __name__=="__main__":unittest.main()
