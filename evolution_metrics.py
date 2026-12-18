"""Bounded local evidence ledger; observations are not an intelligence score."""
import datetime as dt, json, math, re, sqlite3
from pathlib import Path
LABELS={
 "olie-v21-cpp":("OLIE v2.1 C++","llm_accuracy"),
 "olie-v21-python":("OLIE v2.1 Python","llm_accuracy"),
 "olie-v21-arm64":("OLIE v2.1 ARM64","llm_accuracy"),
 "olie-v21-verilog":("OLIE v2.1 Verilog","llm_accuracy"),
 "olie-v21-fpga":("OLIE v2.1 FPGA","llm_accuracy"),
 "olie-v2-cpp":("OLIE v2 C++","llm_accuracy"),
 "olie-v2-python":("OLIE v2 Python","llm_accuracy"),
 "olie-v2-arm64":("OLIE v2 ARM64","llm_accuracy"),
 "olie-v2-verilog":("OLIE v2 Verilog","llm_accuracy"),
 "olie-v2-fpga":("OLIE v2 FPGA","llm_accuracy"),
 "xld-carry":("XLD continuous carry","synthetic_accuracy"),
 "xld-borrow":("XLD continuous borrow","synthetic_accuracy"),
 "lora-coder-v1.json":("LoRA 0.5B","llm_accuracy"),
 "qlora-coder-v2.json":("QLoRA 0.5B","llm_accuracy"),
 "qlora-coder-15b-v1.json":("QLoRA 1.5B","llm_accuracy"),
 "cpu-student-v1.json":("CPU student","synthetic_accuracy"),
 "gpu-student-v1.json":("GPU student carry","synthetic_accuracy")}
def observed(value):
    try:
        x=dt.datetime.fromisoformat(value)
        return x.utcoffset()==dt.timedelta(0)
    except (TypeError,ValueError):return False
def collect_metrics(state):
    p=Path(state)/"evolution-observations.json"
    try:
        if p.is_symlink() or p.stat().st_size>256000:return []
        snapshots=json.loads(p.read_text())
    except (OSError,ValueError):return []
    if not isinstance(snapshots,list):return []
    out=[];seen=set()
    for s in snapshots[-30:]:
        if not isinstance(s,dict) or s.get("schema")!=1 or s.get("node")!="WINDOWS-01" or not observed(s.get("observed_at")):continue
        quality=s.get("quality")
        if not isinstance(quality,list):continue
        for r in quality[:10]:
            if not isinstance(r,dict):continue
            label=LABELS.get(r.get("metric")) if isinstance(r.get("metric"),str) else None
            b,a,n=(r.get(k) for k in ("baseline","candidate","total"))
            digest=r.get("sha256")
            if not label or r.get("kind")!=label[1] or not isinstance(digest,str) or not re.fullmatch("[0-9a-f]{64}",digest):continue
            if any(type(x) is not int for x in (b,a,n)) or not (0<n<=100000 and 0<=b<=n and 0<=a<=n):continue
            key=(r["metric"],digest)
            if key in seen:continue
            seen.add(key)
            out.append(dict(id=r["metric"]+":"+digest,node=s["node"],observed_at=s["observed_at"],kind=label[1],label=label[0],baseline=round(100*b/n,2),candidate=round(100*a/n,2),total=n,unit="%",passed=None,value=None))
        probe=s.get("inference")
        if isinstance(probe,dict) and observed(probe.get("observed_at")) and probe.get("executed") is True and type(probe.get("passed")) is bool and type(probe.get("elapsed_ms")) is int and 0<probe["elapsed_ms"]<=120000:
            key=("inference",probe["observed_at"])
            if key not in seen:
                seen.add(key)
                out.append(dict(id="inference:"+probe["observed_at"],node=s["node"],observed_at=probe["observed_at"],kind="inference_latency",label="Qwen Coder 1.5B cold process",baseline=None,candidate=None,total=None,unit="ms",passed=probe["passed"],value=probe["elapsed_ms"]))
        n,f=s.get("compiler_passed"),s.get("compiler_failed")
        if type(n) is int and type(f) is int and 0<n+f<=1000 and min(n,f)>=0:
            key=("compiler",n,f)
            if key not in seen:
                seen.add(key);out.append(dict(id=f"compiler:{n}:{f}",node=s["node"],observed_at=s["observed_at"],kind="compiler",label="Compiler curriculum",baseline=None,candidate=None,total=n+f,unit="tests",passed=f==0,value=n))
    return out
