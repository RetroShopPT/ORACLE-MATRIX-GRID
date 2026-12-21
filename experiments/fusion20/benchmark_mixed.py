"""Local benchmark: same lookup and outputs, no model invocation."""
import importlib.util
import json
import statistics
import time
import sys
from pathlib import Path
import before
import fusion20 as after
from oracle_routing_v1 import fusion13
HERE=Path(__file__).resolve().parent

def reviewed_module():
    path=Path(sys.argv[1]).resolve()
    spec=importlib.util.spec_from_file_location('zero_candidate',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m

def main():
    m=reviewed_module()
    def lookup(q):return m.lookup_div(q) or fusion13.exact(q)
    workloads={
      "repeated":["O que significa a flag X no 68000?","68000 DIVS.W src=0 dst=4","68000 DIVU.W src=2 dst=8","68000 DIVU.W src=65536 dst=42"]*8,
      "mixed":[f"68000 DIVU.W src={i%4} dst={i}" for i in range(16)]*2,
      "unique":[f"68000 DIVU.W src={i%4} dst={i}" for i in range(32)]}
    result={}
    for name,keys in workloads.items():
        expected=before.batch(keys,allowed=lambda:True,lookup=lookup)
        assert len(expected)==32
        assert after.batch(keys,allowed=lambda:True,lookup=lookup)==expected
        assert after.batch(keys,allowed=lambda:True,lookup=lookup,workers=2)==expected
        assert all(r["status"]=="answered" for r in expected) if name!="repeated" else sum(r["status"]=="unresolved" for r in expected)==8
        values=[[],[]]
        for i in range(41):
            for index in (0,1) if i%2 else (1,0):
                module=(before,after)[index]
                t=time.perf_counter_ns()
                for _ in range(20):
                    rows=module.batch(keys,allowed=lambda:True,lookup=lookup)
                elapsed=(time.perf_counter_ns()-t)/20
                if i:values[index].append(elapsed/1000)
                assert rows==expected
        result[name]={"n":40,"rows":len(keys),"distinct":len(set(keys)),
                      "before_us":statistics.median(values[0]),"after_us":statistics.median(values[1])}
    print(json.dumps(result))
    (HERE/'benchmark.json').write_text(json.dumps(result),encoding='utf8')
if __name__=="__main__":main()
