"""Public synthetic closed-hour batch crash/replay tests."""
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from hourly_batch_replay import resume_batch, Conflict
from publish_once import encode, publish_json_once

START = dt.datetime(2000,1,1,10,tzinfo=dt.timezone.utc)
ONE = dt.timedelta(hours=1)


def digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def fixture(root, count=4):
    root.mkdir()
    comparison = root / "hourly-comparison"
    comparison.mkdir()
    prior = {"period_start_utc": (START-ONE).isoformat(),
             "period_end_utc": START.isoformat(), "windows":{"reports":1}}
    prior_path = comparison / ((START-ONE).strftime("%Y-%m-%dT%H")+".json")
    publish_json_once(prior_path,prior)
    fb = {"state":"pending_oracle_review","facts":[],"local_only":True}
    f = "feedback-supervision-synthetic.json"
    a = "audit-supervision-synthetic.json"
    hours = [(START+i*ONE,{"reports":i+2}) for i in range(count)]
    audit = {"hourly_source_validated":True,"oracle_feedback":{"file":f,"sha256":digest(fb)},
             "closed_hours":[{"hour":t.isoformat(),"windows":w} for t,w in hours]}
    prev_hash, prev_windows = digest(prior), prior["windows"]
    records = []
    for t,w in hours:
        h={"period_start_utc":t.isoformat(),"period_end_utc":(t+ONE).isoformat(),
           "source_audit":a,"source_audit_sha256":digest(audit),
           "prior_hour_sha256":prev_hash,"prior_hour_windows":prev_windows,"windows":w}
        records.append(h)
        prev_hash,prev_windows = digest(h), w
    plan={"audit":audit,"feedback":fb,"hours":records}
    p=root/"synthetic-plan.json"
    publish_json_once(p,plan)
    entries=[(root/f,fb),(root/a,audit)]+[
        (comparison/(t.strftime("%Y-%m-%dT%H")+".json"),h)
        for (t,_),h in zip(hours,records)]
    return p, plan, digest(prior), entries, prior_path


def old_publish(entries):
    """Baseline driver: refuse any existing destination before publishing."""
    if any(p.exists() for p,_ in entries):
        raise FileExistsError("destination_exists")
    for p,obj in entries:
        r=publish_json_once(p,obj,max_bytes=16*1024*1024)
        assert r["sha256"]==digest(obj) and pin(p)==digest(obj)
    assert all(pin(p)==digest(obj) for p,obj in entries)


def pin(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BatchReplayTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"root"
        self.path,self.plan,self.prior,self.entries,self.prior_path=fixture(self.root)

    def resume(self, **kw):
        return resume_batch(self.root,self.path,expected_plan_sha256=kw.pop("plan_pin",digest(self.plan)),
                            expected_prior_sha256=kw.pop("prior_pin",self.prior),**kw)

    def prepublish(self,n):
        for p,obj in self.entries[:n]:
            publish_json_once(p,obj)

    def unchanged(self,paths):
        return [(p.read_bytes(),p.stat().st_ino,p.stat().st_mtime_ns) for p in paths]

    def test_all_prefixes_exact_idempotent(self):
        for k in range(len(self.entries)+1):
            with self.subTest(prefix=k),tempfile.TemporaryDirectory() as d:
                root=Path(d)/"r";p,plan,prior,entries,anchor=fixture(root)
                for target,obj in entries[:k]:
                    publish_json_once(target,obj)
                before=self.unchanged([anchor,p,*[x[0] for x in entries[:k]]])
                if k:
                    with self.assertRaises(FileExistsError):old_publish(entries)
                result=resume_batch(root,p,expected_plan_sha256=digest(plan),expected_prior_sha256=prior)
                self.assertEqual(result["prefix_adopted"],k)
                self.assertEqual(result["states"][:k],["adopted"]*k)
                self.assertEqual(result["hours"],4)
                self.assertTrue(result["verified"])
                self.assertEqual(before,self.unchanged([anchor,p,*[x[0] for x in entries[:k]]]))
                for target,obj in entries:self.assertEqual(target.read_bytes(),encode(obj))
                again=resume_batch(root,p,expected_plan_sha256=digest(plan),expected_prior_sha256=prior)
                self.assertEqual(again["states"],["adopted"]*len(entries))

    def test_new_process_after_real_exit(self):
        # A child publishes feedback, audit and first hour, then really exits.
        script=("import sys,os,json;from pathlib import Path;"
                "from hourly_batch_replay import resume_batch;import hourly_batch_replay as m;"
                "from unittest.mock import patch;"
                "actual=m._publish_or_adopt;counter=[0];"
                "exec('def f(*a):\\n r=actual(*a)\\n counter[0]+=1\\n if counter[0]==3: os._exit(79)\\n return r');"
                "ctx=patch.object(m,'_publish_or_adopt',side_effect=f);ctx.start();"
                "resume_batch(Path(sys.argv[1]),Path(sys.argv[2]),expected_plan_sha256=sys.argv[3],expected_prior_sha256=sys.argv[4])")
        args=[str(self.root),str(self.path),digest(self.plan),self.prior]
        run=subprocess.run([sys.executable,"-c",script,*args],cwd=Path(__file__).parent,timeout=10)
        self.assertEqual(run.returncode,79)
        self.assertEqual(sum(p.exists() for p,_ in self.entries),3)
        check=("from pathlib import Path;import json,sys;"
               "from hourly_batch_replay import resume_batch;"
               "print(json.dumps(resume_batch(Path(sys.argv[1]),Path(sys.argv[2]),expected_plan_sha256=sys.argv[3],expected_prior_sha256=sys.argv[4])))")
        done=subprocess.run([sys.executable,"-c",check,*args],cwd=Path(__file__).parent,timeout=10,capture_output=True,check=True)
        self.assertEqual(json.loads(done.stdout)["prefix_adopted"],3)
        self.assertEqual(sum(p.exists() for p,_ in self.entries),6)

    def test_conflict_after_gap_refused_without_writes(self):
        p,obj=self.entries[-1];publish_json_once(p,{"wrong":True})
        before=self.unchanged([p])
        with self.assertRaisesRegex(Conflict,"artifact_conflict"):self.resume()
        self.assertEqual(before,self.unchanged([p]))
        self.assertEqual(sum(q.exists() for q,_ in self.entries),1)

    def test_exact_orphan_after_gap_refused(self):
        p,obj=self.entries[-1];publish_json_once(p,obj)
        with self.assertRaisesRegex(Conflict,"noncontiguous_prefix"):self.resume()
        self.assertEqual(sum(q.exists() for q,_ in self.entries),1)

    def test_pin_and_prior(self):
        with self.assertRaisesRegex(Conflict,"plan_pin_mismatch"):self.resume(plan_pin="0"*64)
        with self.assertRaisesRegex(Conflict,"prior_checkpoint_mismatch"):self.resume(prior_pin="0"*64)
        self.assertFalse(any(p.exists() for p,_ in self.entries))

    def test_noncanonical_rejected(self):
        self.path.write_bytes(json.dumps(self.plan,indent=2).encode())
        with self.assertRaisesRegex(Conflict,"noncanonical_object"):self.resume(plan_pin=pin(self.path))

    def test_links_and_coverage(self):
        for change in (
                lambda p:p["hours"][2].update(prior_hour_sha256="0"*64),
                lambda p:p["hours"][2].update(prior_hour_windows={"reports":999}),
                lambda p:p["hours"][2].update(period_start_utc=p["hours"][1]["period_start_utc"]),
                lambda p:p["hours"][2].update(source_audit_sha256="0"*64),
                lambda p:p["audit"].update(hourly_source_validated=False),
                lambda p:p["audit"]["oracle_feedback"].update(file="../escape.json"),
                lambda p:p["hours"][0].update(source_audit="../escape.json"),
                lambda p:p["audit"]["closed_hours"][0].update(windows={"reports":999}),
                lambda p:p["feedback"].update(local_only=False)):
            with self.subTest(change=change):
                v=copy.deepcopy(self.plan);change(v);self.path.write_bytes(encode(v))
                with self.assertRaises(Conflict):self.resume(plan_pin=pin(self.path))
                self.assertFalse(any(p.exists() for p,_ in self.entries))

    def test_guard_after_prefix(self):
        self.prepublish(2)
        def guard():raise RuntimeError("private reason")
        with self.assertRaisesRegex(Conflict,"guard_stopped"):self.resume(guard=guard)
        self.assertEqual(sum(p.exists() for p,_ in self.entries),2)

    def test_guard_after_one_new_artifact_can_resume(self):
        def guard():
            if self.entries[0][0].exists():
                raise RuntimeError("pause")
        with self.assertRaisesRegex(Conflict,"guard_stopped"):self.resume(guard=guard)
        self.assertEqual(sum(p.exists() for p,_ in self.entries),1)
        self.assertEqual(self.resume()["prefix_adopted"],1)

    def test_prior_changed_and_missing_plan(self):
        self.prior_path.write_bytes(encode({"wrong":True}))
        with self.assertRaisesRegex(Conflict,"prior_checkpoint_mismatch"): self.resume()
        self.path.unlink()
        with self.assertRaisesRegex(Conflict,"plan_pin_mismatch"):self.resume()
        self.assertFalse(any(p.exists() for p,_ in self.entries))

    def test_symlink_refused(self):
        p,_=self.entries[0]
        try:p.symlink_to(self.path)
        except OSError:self.skipTest("symlink not available")
        with self.assertRaises(Conflict):self.resume()
        self.assertTrue(p.is_symlink())
        self.assertFalse(any(q.exists() for q,_ in self.entries[1:]))

if __name__=="__main__":unittest.main()
