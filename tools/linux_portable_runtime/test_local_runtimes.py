"""Bounded local-only validation; no persistent listeners or model promotion."""
import fcntl, json, os, re, socket, subprocess, time, urllib.error, urllib.request
from pathlib import Path
root=Path(__file__).resolve().parent
runtime=root/"runtime"/"usr"
lib=runtime/"lib"/"x86_64-linux-gnu"
def port():
    with socket.socket() as s:s.bind(("127.0.0.1",0));return s.getsockname()[1]
def stop(p):
    if p.poll() is None:
        p.terminate()
        try:p.wait(5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
def memory_available():
    return int(re.search(r"MemAvailable:\s+(\d+)",Path("/proc/meminfo").read_text()).group(1))*1024
with (root/"setup.lock").open("a") as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if memory_available()<3*1024**3:raise SystemExit("Resource gate: RAM")
    nport=port()
    with (root/"reports"/"nats-smoke.log").open("w") as log:
        proc=subprocess.Popen([str(runtime/"sbin"/"nats-server"),"-a","127.0.0.1","-p",str(nport)],stdout=log,stderr=log)
        try:
            for _ in range(50):
                try:s=socket.create_connection(("127.0.0.1",nport),timeout=.5);break
                except OSError:
                    if proc.poll() is not None:raise RuntimeError("NATS process exited")
                    time.sleep(.1)
            else:raise RuntimeError("NATS startup timeout")
            with s,s.makefile("rb") as f:
                assert f.readline().startswith(b"INFO ")
                s.sendall(b'CONNECT {"verbose":false}\r\nSUB oracle.synthetic.probe 1\r\nPUB oracle.synthetic.probe 4\r\nPASS\r\nPING\r\n')
                assert f.readline()==b"MSG oracle.synthetic.probe 1 4\r\n"
                assert f.read(6)==b"PASS\r\n"
                assert f.readline()==b"PONG\r\n"
            print("NATS local publish/subscribe PASS",flush=True)
        finally:stop(proc)
    model=root/"models"/"qwen2.5-coder-0.5b-instruct-q4_k_m.gguf"
    env={**os.environ,"GGML_BACKEND_PATH":str(lib/"ggml/backends0/libggml-cpu-haswell.so"),"LD_LIBRARY_PATH":str(lib)+":"+str(lib/"llama"),"LLAMA_OFFLINE":"1"}
    pnum=port();url=f"http://127.0.0.1:{pnum}"
    report={"scope":"loopback only; small candidate, no production routing","nats_pubsub":"pass","model":"Qwen2.5-Coder-0.5B-Instruct Q4_K_M","cases":[]}
    with (root/"reports"/"llama-smoke.log").open("w") as log:
        started=time.monotonic()
        proc=subprocess.Popen(["nice","-n","10",str(runtime/"bin"/"llama-server"),"--host","127.0.0.1","--port",str(pnum),"-m",str(model),"--offline","-t","2","-tb","2","-c","512","-ngl","0","--parallel","1"],env=env,stdout=log,stderr=log)
        try:
            for _ in range(100):
                if proc.poll() is not None:raise RuntimeError("llama-server exited; see local log")
                try:
                    with urllib.request.urlopen(url+"/health",timeout=1) as r:
                        if r.status==200:break
                except (OSError,urllib.error.URLError):pass
                time.sleep(.25)
            else:raise RuntimeError("llama-server startup timeout")
            report["startup_s"]=round(time.monotonic()-started,3)
            for prompt,expected in [("Reply with only the decimal integer: 7 + 5 = ?","12"),("Reply with only the decimal integer: 3 * 4 = ?","12"),("Python: What does 5 & 3 evaluate to? Answer only the decimal integer.","1")]:
                if memory_available()<2*1024**3:raise RuntimeError("Resource guard")
                payload=json.dumps({"model":"local","messages":[{"role":"user","content":prompt}],"temperature":0,"max_tokens":12,"stream":True}).encode()
                req=urllib.request.Request(url+"/v1/chat/completions",data=payload,headers={"Content-Type":"application/json"})
                t=time.monotonic();ttft=None;chunks=[]
                with urllib.request.urlopen(req,timeout=30) as resp:
                    for raw in resp:
                        if not raw.startswith(b"data: "):continue
                        data=raw[6:].strip()
                        if data==b"[DONE]":break
                        choices=json.loads(data).get("choices",[])
                        content=choices[0].get("delta",{}).get("content","") if choices else ""
                        if content:
                            if ttft is None:ttft=time.monotonic()-t
                            chunks.append(content)
                answer="".join(chunks).strip()
                report["cases"].append({"expected":expected,"actual":answer,"correct":answer==expected,"ttft_ms":round(ttft*1000,1) if ttft is not None else None,"total_ms":round((time.monotonic()-t)*1000,1)})
            status=Path(f"/proc/{proc.pid}/status").read_text()
            report["rss_kib"]=int(re.search(r"VmRSS:\s+(\d+)",status).group(1))
        finally:stop(proc)
    report["correct"]=sum(x["correct"] for x in report["cases"])
    (root/"reports"/"local-runtime-smoke.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report),flush=True)
