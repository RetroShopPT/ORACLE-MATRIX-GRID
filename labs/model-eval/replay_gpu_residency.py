"""Replay a fixed synthetic two-snapshot-per-case trace on both protocols."""
import contextlib
import io
import inspect
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from test_residency_contract import Wire, IDENT, SEED

COLD = {"models":[]}
FULL = {"models":[{"name":"test","model":"test","digest":IDENT["model_revision"],
                   "size":5000,"size_vram":5000,"context_length":1024}]}
def fake(**kw):
    return {"models":[dict(FULL["models"][0],**kw)]}

def replay(strict, snapshots):
    # Old protocol receives pre-request snapshots only; the candidate receives
    # precisely the same trace including the post-response snapshots.
    before = iter(snapshots[::2])
    both = iter(snapshots)
    wire = Wire()
    def legacy():
        rows=next(before)["models"]
        return "resident" if any(r["name"]=="test" for r in rows) else "cold"
    opts = (dict(observe_processes=lambda:next(both)) if strict
            else dict(observe_residency=legacy))
    with tempfile.TemporaryDirectory() as tmp:
        with ProbeCheckpoint(Path(tmp)/"checkpoint.db",IDENT) as cp:
            with patch.object(probe.urllib.request,"build_opener",return_value=wire):
                with contextlib.redirect_stdout(io.StringIO()):
                    try:
                        report=probe.run("http://127.0.0.1:12345","test","ollama",
                                    SEED,lambda:None,checkpoint=cp,keep_alive_s=30,**opts)
                        status="completed"
                    except RuntimeError as err:
                        status=type(err).__name__
            saved=cp.db.execute("select count(*) from cases").fetchone()[0]
    return {"dispatched":len(wire.calls),"saved":saved,"status":status}

if __name__=="__main__":
    strict="observe_processes" in inspect.signature(probe.run).parameters
    control=[COLD]+[FULL]*47
    scenarios={"control":control}
    for key,bad in (("first_post_cpu",fake(size_vram=0)),("first_post_digest",fake(digest="b"*64)),
                    ("first_post_context",fake(context_length=2048)),("final_post_evicted",COLD)):
        trace=list(control)
        trace[-1 if key=="final_post_evicted" else 1]=bad
        scenarios[key]=trace
    print(json.dumps({key:replay(strict,trace) for key,trace in scenarios.items()},sort_keys=True))
