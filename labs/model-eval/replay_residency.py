"""Reproduce the observed missing-residency failure with a deterministic fake server.

No network, no real latency or model-quality claims. The fake server can
honor an explicit TTL, or ignore it; its default always unloads.
"""
import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from test_resumable_probe import MockOllama

SEED=103

class MockResident(MockOllama):
    def __init__(self, honor):
        super().__init__(probe.cases(SEED))
        self.honor=honor
        self.resident=False
        self.cold=0
        self.wire=[]
    def observe(self):
        return "resident" if self.resident else "cold"
    def open(self, request, timeout):
        data=json.loads(request.data)
        self.wire.append(data.get("keep_alive"))
        self.cold+=not self.resident
        response=super().open(request,timeout)
        self.resident=self.honor and bool(data.get("keep_alive"))
        return response

def replay(explicit,honor):
    server=MockResident(honor)
    identity=dict(node="fixture",engine_revision="fixture",model_revision="a"*64,
                  device="fixture",execution_config="fixed")
    status="complete"
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"holdout.sqlite3"
        with ProbeCheckpoint(path,identity) as cp:
            try:
                opts=dict(keep_alive_s=30,observe_residency=server.observe) if explicit else {}
                with patch.object(probe.urllib.request,"build_opener",return_value=server),contextlib.redirect_stdout(io.StringIO()):
                    report=probe.run("http://127.0.0.1:12345","test","ollama",SEED,lambda:None,checkpoint=cp,**opts)
            except RuntimeError as e:
                if type(e).__name__!="ResidencyDeferred":raise
                status="deferred_before_next_request"
                report=None
            saved=cp.db.execute("select count(*) from cases").fetchone()[0]
    return dict(explicit=explicit,honor=honor,status=status,requests=len(server.calls),
                unique=len(set(server.calls)),cold=server.cold,saved=saved,
                correct=report["correct"] if report else None,
                pinned_ttl=all(x==30 for x in server.wire))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--legacy",action="store_true");a=p.parse_args()
    for honor in (True,False):print(json.dumps(replay(not a.legacy,honor),sort_keys=True))
