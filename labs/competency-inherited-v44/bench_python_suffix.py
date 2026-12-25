"""One-shot diagnostic comparison on synthetic fixture only."""
import argparse
import importlib.util
import json
from pathlib import Path
import math
import statistics
import time

from audit_v42_python_suffix import audit
from test_audit_v42_python_suffix import fixture
from audit_v42_c_suffix import audit as current_c
import test_audit_v42_c_suffix as cfixture

def run(baseline, count=40):
    spec=importlib.util.spec_from_file_location("baseline_suffix",baseline)
    old=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    f=fixture()
    c=cfixture.SuffixTests()
    c.setUp()
    args=(f.runs,f.bank,f.names[-1],f.pin,f.rev)
    cargs=(c.runs,c.bank,c.names[-1],c.pin,c.rev)
    try:
        # Preserve the C audit result exactly in the pre-change fixture.
        if old.audit(*cargs)!=current_c(*cargs):
            raise AssertionError("C diagnostic changed")
        times={"baseline_rejection":[],"candidate_diagnostic":[]}
        result=None
        for i in range(count):
            variants=[("baseline_rejection",old.audit),("candidate_diagnostic",audit)]
            if i%2: variants.reverse()
            for name,fn in variants:
                start=time.perf_counter_ns()
                try:
                    value=fn(*args)
                except ValueError as exc:
                    if name!="baseline_rejection" or str(exc)!="unsupported experiment provenance":
                        raise
                else:
                    if name!="candidate_diagnostic":
                        raise AssertionError("baseline unexpectedly qualified Python")
                    if result is None: result=value
                    if result!=value or value["evaluation_admitted"]:
                        raise AssertionError("inconsistent diagnostic")
                times[name].append((time.perf_counter_ns()-start)/1e6)
        return {"pairs":count,"p50_p95_ms":{k:[round(statistics.median(v),3),
                 round(sorted(v)[math.ceil(.95*count)-1],3)] for k,v in times.items()},
                "same_c_diagnostic":True,"python_diagnostic":result}
    finally:
        f.doCleanups()
        c.doCleanups()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.baseline),sort_keys=True,indent=2))
