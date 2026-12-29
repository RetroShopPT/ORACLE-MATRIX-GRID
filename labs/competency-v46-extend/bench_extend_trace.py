"""Paired synthetic trace classification; no data admission or model evaluation."""
import hashlib
import json
import math
import platform
import statistics
import time
from test_extend_trace import make_cases,mutate
from extend_trace import proposal_trace,verify_trace,final_only


def evaluate(rounds=15, guard=lambda:None):
    cases=[]
    for i,(initial,program) in enumerate(make_cases()):
        if i%64==0:guard()
        trace=proposal_trace(initial,program);last=len(trace)-1
        k=i%last;slot=i%13
        cases.extend(((initial,program,trace,None),
                      (initial,program,mutate(trace,k,slot),k),
                      (initial,program,mutate(trace,last,slot),last),
                      (initial,program,mutate(mutate(trace,k,slot),last,(slot+1)%13),k)))
    digest=hashlib.sha256(json.dumps(cases,separators=(",",":")).encode()).hexdigest()
    functions={"final_only":final_only,"trace":verify_trace}
    counts={};samples={k:[] for k in functions}
    for r in range(rounds):
        for name in (list(functions) if r%2==0 else list(reversed(functions))):
            guard()
            exact=wrong_accept=wrong_reject=located=0
            elapsed=0
            for off in range(0,len(cases),64):
                guard()
                t=time.perf_counter_ns()
                for state,program,trace,expected in cases[off:off+64]:
                    v=functions[name](state,program,trace)
                    ok=v if name=="final_only" else v["verified"]
                    exact+=ok==(expected is None)
                    wrong_accept+=ok and expected is not None
                    wrong_reject+=not ok and expected is None
                    if name=="trace" and expected is not None:
                        located+=v["first_step"]==expected
                elapsed+=time.perf_counter_ns()-t
            record=dict(exact=exact,false_accept=wrong_accept,false_reject=wrong_reject,first_step_exact=located)
            if name in counts:assert counts[name]==record
            counts[name]=record;samples[name].append(elapsed/1e6)
        assert hashlib.sha256(json.dumps(cases,separators=(",",":")).encode()).hexdigest()==digest
    for name in functions:
        counts[name].update(p50_ms=statistics.median(samples[name]),
                            p95_ms=sorted(samples[name])[math.ceil(rounds*.95)-1],
                            samples_ms=samples[name])
    assert counts["trace"]["exact"]==len(cases) and counts["trace"]["first_step_exact"]==1536
    return {"scope":"synthetic_trace_classification","rounds":rounds,"cases":len(cases),
            "programs":512,"valid":512,"faulty":1536,"cases_sha256":digest,"metrics":counts,
            "python":platform.python_version(),"machine":platform.machine(),"system":platform.system(),
            "weights_improved":False,"native_arm_execution":False}

if __name__=="__main__":print(json.dumps(evaluate(),sort_keys=True,indent=2))
