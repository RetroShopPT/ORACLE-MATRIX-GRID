"""Synthetic filesystem restart test. No production files or model calls."""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from resumable_overlap import Snapshot, encode, digest
from resume_directory import qualify_directory
from test_resume_directory import write_case
from test_overlap_journal import fixture

def child(path, orphan):
    # Independent process, exact same synthetic snapshot. Publish two receipts
    # and emit their readback pins; optional crash after writing a third.
    s,rs,_=fixture()
    pins=write_case(Path(path),s,rs[:2])
    for name in ("source-manifest-private.json","chunk-0001.json","chunk-0002.json"):
        with (Path(path)/name).open("r+b") as f:os.fsync(f.fileno())
    assert digest((Path(path)/"source-manifest-private.json").read_bytes())==pins["manifest_sha256"]
    assert digest((Path(path)/"chunk-0002.json").read_bytes())==pins["trusted_tip"]
    print(json.dumps(pins),flush=True)
    if orphan:
        with (Path(path)/"chunk-0003.json").open("xb") as f:
            f.write(rs[2]);f.flush();os.fsync(f.fileno())
        os._exit(17)

def baseline(root):
    # Existing orchestration wrapper checked existence before any continuation.
    if root.exists():
        return "blocked"
    return "new"

def candidate(s,root,pins):
    try:
        p=qualify_directory(s,root,**pins)
    except (ValueError,OSError):
        return "blocked",None
    return ("complete" if p.next_name is None else "resume"),p

def run():
    s,rs,_=fixture()
    cases=[]
    with tempfile.TemporaryDirectory() as d:
        parent=Path(d)
        # Process exited before the supervisor restarted, not just object recreation.
        for key,orphan in (("normal_restart",False),("orphan_after_crash",True)):
            root=parent/key;root.mkdir()
            cp=subprocess.run([sys.executable,__file__,"child",str(root),str(int(orphan))],
                              capture_output=True,text=True,timeout=10)
            assert cp.returncode==(17 if orphan else 0),cp.stderr
            pins=json.loads(cp.stdout)
            cases.append((key,root,s,pins,"blocked" if orphan else "resume"))
        for key in ("missing","wrong_tip","mutated_prefix","unknown_entry","empty_journal","complete"):
            root=parent/key;root.mkdir()
            snapshot=s
            seq=rs[:2]
            if key=="empty_journal":seq=[]
            if key=="complete":
                snapshot=Snapshot(b"",0,"a"*64,s.candidates)
                seq=[encode(snapshot.advance())]
            pins=write_case(root,snapshot,seq)
            goal={"empty_journal":"resume","complete":"complete"}.get(key,"blocked")
            if key=="missing":(root/"chunk-0001.json").unlink()
            if key=="wrong_tip":pins["trusted_tip"]="f"*64
            if key=="mutated_prefix":
                p=root/"chunk-0001.json";p.write_bytes(p.read_bytes()+b" ")
            if key=="unknown_entry":(root/"unrecognised").write_bytes(b"")
            cases.append((key,root,snapshot,pins,goal))
        outputs=[]
        for key,root,snapshot,pins,goal in cases:
            before={p.name:digest(p.read_bytes()) for p in root.iterdir()}
            ref=baseline(root);result,prefix=candidate(snapshot,root,pins)
            assert result==goal
            if key=="normal_restart":
                assert encode(snapshot.advance(prefix.previous,tip=prefix.tip,max_lines=40))==rs[2]
            assert before=={p.name:digest(p.read_bytes()) for p in root.iterdir()}
            outputs.append(dict(case=key,expected=goal,baseline=ref,candidate=result))
        a=[];b=[]
        for i in range(120):
            for method,arr in ((("reference",a),("candidate",b)) if i%2==0 else (("candidate",b),("reference",a))):
                t=time.perf_counter_ns()
                for _,root,snapshot,pins,goal in cases:
                    if method=="reference":baseline(root)
                    else:assert candidate(snapshot,root,pins)[0]==goal
                arr.append((time.perf_counter_ns()-t)/1e6)
        metric=lambda a:{"p50_ms":round(statistics.median(a),6),"p95_ms":round(sorted(a)[113],6)}
        print(json.dumps(dict(cases=outputs,baseline_correct=sum(c["baseline"]==c["expected"] for c in outputs),
              candidate_correct=sum(c["candidate"]==c["expected"] for c in outputs),pairs=120,
              baseline=metric(a),candidate=metric(b),process_restart=True,
              crash_exit_code=17,continuation_bytes_equal=True,directory_hashes_unchanged=True,
              limitations="synthetic isolated filesystem; existing wrapper rejects all existing dirs; no real crash recovery, scanner timing, GRID or model gain"),sort_keys=True))
if __name__=="__main__":
    if len(sys.argv)>1:child(sys.argv[2],bool(int(sys.argv[3])))
    else:run()
