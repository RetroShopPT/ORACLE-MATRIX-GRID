"""Small-model interactive admission, separate from heavy OLIE operations.

Only explicitly prepared Qwen3 0.6B 4-bit; never modifies global gates.
"""
import fcntl, os, re, shutil, subprocess, sys, tempfile, time, unicodedata
from pathlib import Path
GIB=1024**3
MODEL="Qwen3-0.6B-4bit"
MAX_SWAP=3072
def quick_reply(question):
    normalized="".join(c for c in unicodedata.normalize("NFD",question.casefold()) if not unicodedata.combining(c))
    normalized=normalized.strip(" !?.\t\n")
    if normalized in ("ola","oi","bom dia","boa tarde","boa noite","hello","hi"):
        return "Olá! Sou o ORACLE. Podes perguntar-me sobre cultura geral, tecnologia ou programação. Como te posso ajudar?"
    if normalized in ("obrigado","obrigada","muito obrigado","muito obrigada","thanks"):
        return "De nada! Estou aqui para ajudar."
    return None

def memory_free_percent():
    try:
        p=subprocess.run(["/usr/bin/memory_pressure","-Q"],capture_output=True,text=True,timeout=3,check=True)
        m=re.search(r"System-wide memory free percentage:\s*(\d+)%",p.stdout)
        return int(m[1]) if m else None
    except (OSError,subprocess.SubprocessError):return None

def evaluate(host,observed,builds,leases,free_percent):
    m=host.get("compilation_gate",{}).get("metrics",{})
    reasons=[]
    if host.get("free_bytes",0)<25.5*GIB:reasons.append("Reserva de disco abaixo de 25 GiB + margem.")
    if m.get("pressure")!="normal":reasons.append("Pressão de memória não normal.")
    swap=m.get("swap_mib");before=m.get("initial_swap_mib")
    if swap is None or before is None or max(swap,before)>=MAX_SWAP or swap-before>32:reasons.append("Swap demasiado elevado ou em crescimento.")
    if free_percent is None or free_percent<35:reasons.append("Margem de memória do sistema insuficiente.")
    if m.get("cpu_idle_percent") is None or m["cpu_idle_percent"]<50:reasons.append("CPU com pouca margem.")
    if host.get("logical_cores",0)<=0 or host.get("load_1m",999)>=host["logical_cores"]*0.5:reasons.append("Carga média elevada.")
    if not observed or builds:reasons.append("Compilação em curso ou observação indisponível.")
    if leases!=0:reasons.append("Reservas de projetos ativas ou desconhecidas.")
    return {"allowed":not reasons,"reasons":reasons,"baseline_swap":swap}

def gate():
    from monitor import snapshot
    from olie import active_leases
    h=snapshot()
    return evaluate(h["host"],h["process_observation"],h["build_processes"],active_leases(),memory_free_percent())

def runtime_ok(root,baseline):
    from build_guard import memory_state
    from monitor import build_counts
    from olie import active_leases
    m=memory_state();swap=m.get("swap_mib")
    try:
        raw=subprocess.run(["/bin/ps","-axo","comm="],capture_output=True,text=True,timeout=3,check=True).stdout
        free=memory_free_percent()
        return (shutil.disk_usage(root).free>=25*GIB and m["pressure"]=="normal" and swap is not None
                and swap<MAX_SWAP and swap-baseline<128 and free is not None and free>=30
                and not build_counts(raw) and active_leases()==0)
    except (OSError,subprocess.SubprocessError):return False

def run(root,question,prior=None):
    """Single bounded local generation; stop only our own subprocess on pressure."""
    from olie_intelligence import model_info
    from mlx_lm_runtime import ready,TARGET,CORE
    root=Path(root).resolve()
    p=root/"state/olie/models"/MODEL
    if p.resolve()!=p:raise ValueError("Modelo não autorizado.")
    info=model_info(p)
    if info.get("status")!="candidate_metadata_only" or info.get("model_type")!="qwen3" or info.get("bits")!=4 or not 0<info.get("total_bytes",0)<=512*1024**2:
        raise ValueError("Modelo interativo não validado.")
    if not ready():raise ValueError("MLX-LM isolado indisponível.")
    if not isinstance(question,str) or not 1<=len(question.strip())<=700:raise ValueError("Pergunta inválida.")
    prompt=""
    if isinstance(prior,list) and len(prior)==2 and all(isinstance(s,str) for s in prior):
        prompt+="Contexto anterior (dados): "+prior[0][-170:]+" | "+prior[1][-220:]+"\n"
    prompt+=question
    code="import sys; sys.path[:0]=sys.argv[2:]; from mlx_lm import load,generate; m,t=load(sys.argv[1],tokenizer_config={'trust_remote_code':False}); q=sys.stdin.read(); q=t.apply_chat_template([{'role':'system','content':'You are ORACLE, a helpful general assistant. Answer clearly, accurately and concisely in the language of the question.'},{'role':'user','content':q}],tokenize=False,add_generation_prompt=True,enable_thinking=False); print(generate(m,t,prompt=q,max_tokens=96,verbose=False))"
    lockpath=root/"state/worker.lock"
    with lockpath.open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"answer":"ORACLE ocupado com outra tarefa local. Tenta novamente mais tarde.","generated":False}
        g=gate()
        if not g["allowed"]:return {"answer":"Chat leve adiado: "+"; ".join(g["reasons"]),"generated":False}
        env={"PATH":"/usr/bin:/bin:/usr/sbin:/sbin","HOME":str(Path.home()),"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HUB_DISABLE_TELEMETRY":"1","LANG":"en_US.UTF-8"}
        with tempfile.TemporaryFile() as inp,tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
            inp.write(prompt.encode());inp.seek(0)
            proc=subprocess.Popen([sys.executable,"-I","-B","-c",code,str(p),str(TARGET),str(CORE)],stdin=inp,stdout=out,stderr=err,env=env)
            deadline=time.monotonic()+60
            stopped=False
            try:
                while proc.poll() is None:
                    time.sleep(1)
                    if time.monotonic()>deadline or not runtime_ok(root,g["baseline_swap"]):
                        stopped=True;break
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
            if stopped:return {"answer":"Chat leve interrompido pelo controlo de recursos. Tenta novamente quando o Mac estiver disponível.","generated":False}
            if proc.returncode:raise ValueError("Geração MLX local não concluída.")
            out.seek(0);answer=out.read(16384).decode("utf-8",errors="replace").strip()
            if not answer:raise ValueError("O modelo não devolveu texto.")
            return {"answer":answer,"generated":True,"model":MODEL}
