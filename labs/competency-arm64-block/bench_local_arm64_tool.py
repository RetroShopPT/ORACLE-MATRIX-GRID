"""One-shot synthetic comparison; not a live gateway or model benchmark."""
import json
import math
import platform
import random
import statistics
import subprocess
import tempfile
import time
from pathlib import Path
from block import prompt
from exact_arm64_block_route import answer
import local_arm64_tool as tool

def wire(rows):
    return json.dumps({"tool":tool.TOOL,"args":{"cases":rows}},
                      separators=(",",":")).encode()

def allowed():
    return True

def text_bridge(raw):
    # Same envelope and admission checks; old exact text solver per operand.
    rows=tool.decode(raw)
    tool._gate(allowed)
    values=[int(answer(prompt(x,y))) for x,y in rows]
    tool._gate(allowed)
    return tool._result(values)

def typed(raw):
    return tool.dispatch(raw,allowed)

def reference(rows):
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"ref"
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",
                        str(Path(__file__).with_name("reference.c")),"-o",str(exe)],check=True)
        data="".join(f"{x} {y}\n" for x,y in rows)
        result=subprocess.run([str(exe)],input=data,text=True,capture_output=True,check=True)
        values=[int(line.split()[1]) for line in result.stdout.splitlines()]
        assert len(values)==len(rows)
        return values

def samples(fn,raw,n):
    values=[]
    for _ in range(n):
        start=time.perf_counter_ns()
        fn(raw)
        values.append((time.perf_counter_ns()-start)/1000)
    values.sort()
    return statistics.median(values),values[math.ceil(0.95*n)-1]

def main():
    rng=random.Random(741024)
    edge=[0,1,2,0x7fffffff,0x80000000,0xfffffffe,0xffffffff]
    rows=list(dict.fromkeys([(x,y) for x in edge for y in edge]+
                            [(rng.getrandbits(32),rng.getrandbits(32)) for _ in range(50000)]))
    expected=reference(rows)
    errors=[0,0]
    for i in range(0,len(rows),tool.MAX_CASES):
        raw=wire(rows[i:i+tool.MAX_CASES])
        oracle=expected[i:i+tool.MAX_CASES]
        for j,fn in enumerate((text_bridge,typed)):
            result=fn(raw)["results"]
            assert len(result)==len(oracle)
            errors[j]+=sum(a!=b for a,b in zip(result,oracle))
    assert errors==[0,0]
    metrics={}
    for size in (1,16,256):
        raw=wire(rows[-size:])
        assert text_bridge(raw)==typed(raw)
        for fn in (text_bridge,typed):
            for _ in range(20): fn(raw)
        a,b=[],[]
        for i in range(12):
            if i%2==0:
                a.append(samples(text_bridge,raw,120));b.append(samples(typed,raw,120))
            else:
                b.append(samples(typed,raw,120));a.append(samples(text_bridge,raw,120))
        metrics[size]={"text_us":[round(statistics.median(v[k] for v in a),3) for k in (0,1)],
                       "typed_us":[round(statistics.median(v[k] for v in b),3) for k in (0,1)]}
    print(json.dumps({"unique_synthetic_cases":len(rows),"errors":errors,
                      "python":platform.python_version(),"machine":platform.machine(),
                      "compiler":subprocess.check_output(["cc","--version"],text=True).splitlines()[0],
                      "pairs":12,"samples_per_pair":120,"metrics_p50_p95":metrics},indent=2))

if __name__=="__main__":
    main()
