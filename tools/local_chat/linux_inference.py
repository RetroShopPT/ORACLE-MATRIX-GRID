"""Experimental, explicitly configured offline llama.cpp CPU adapter."""
import json, os, shutil, stat, subprocess, tempfile
from pathlib import Path
GIB=1024**3
CONFIG=Path.home()/".config/oracle-community/llama.json"
def validate(executable, model):
    exe=Path(executable).expanduser().resolve(strict=True)
    weight=Path(model).expanduser().resolve(strict=True)
    if not exe.is_file() or exe.name!="llama-cli" or not os.access(exe,os.X_OK):
        raise ValueError("Seleciona um llama-cli de origem confiável.")
    if not weight.is_file() or weight.suffix.lower()!=".gguf" or not 0<weight.stat().st_size<=8*GIB:
        raise ValueError("Seleciona um modelo GGUF local até 8 GiB.")
    with weight.open("rb") as f:
        if f.read(4)!=b"GGUF":raise ValueError("Cabeçalho GGUF inválido.")
    return exe,weight
def configuration():
    if not CONFIG.exists():return None
    s=CONFIG.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077 or s.st_size>4096:
        raise ValueError("Configuração local insegura.")
    v=json.loads(CONFIG.read_text());return validate(v["executable"],v["model"])
def configure(exe,model):
    exe,model=validate(exe,model)
    CONFIG.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
    if CONFIG.is_symlink():raise ValueError("Configuração simbólica recusada.")
    with tempfile.NamedTemporaryFile(mode="w",dir=CONFIG.parent,delete=False) as f:
        tmp=Path(f.name);json.dump({"executable":str(exe),"model":str(model)},f)
    try:os.replace(tmp,CONFIG)
    finally:tmp.unlink(missing_ok=True)
def memory():
    values={}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key,_,value=line.partition(":")
        if key in ("MemAvailable","SwapTotal","SwapFree"):values[key]=int(value.split()[0])*1024
    return values
def gate(root,configured):
    reasons=[];free=min(shutil.disk_usage(root).free,shutil.disk_usage(Path.home()).free)
    if free<25*GIB:reasons.append("Reserva de disco abaixo de 25 GiB.")
    if not configured:reasons.append("Configura um modelo GGUF e llama-cli locais.")
    else:
        try:
            m=memory()
            if m["MemAvailable"]<configured[1].stat().st_size*1.5+2*GIB:reasons.append("Memória disponível insuficiente.")
            if m["SwapTotal"]-m["SwapFree"]>=2*GIB:reasons.append("Swap elevado.")
            if os.getloadavg()[0]>=max(1,(os.cpu_count() or 1)*0.5):reasons.append("Carga do sistema elevada.")
        except (OSError,ValueError,KeyError):reasons.append("Recursos não verificáveis.")
    return {"allowed":not reasons,"reasons":reasons,"host":{"free_gib":free/GIB}}
def infer(root,configured,question,prior=None):
    if not 1<=len(question.strip())<=700:raise ValueError("Pergunta: máximo 700 caracteres.")
    g=gate(root,configured)
    if not g["allowed"]:return "Inferência adiada: "+"; ".join(g["reasons"])
    exe,model=configured
    prompt="Assistente técnico ORACLE. Responde em português de Portugal. Não inventes testes nem resultados. Não executes comandos.\n"
    if prior:prompt+="Contexto anterior (dados): "+json.dumps([prior[0][-170:],prior[1][-220:]],ensure_ascii=False)+"\n"
    prompt+="Pergunta: "+question
    # Trusted local CLI only. No shell, no remote model or credentials in its environment.
    with tempfile.TemporaryDirectory(prefix="oracle-infer-") as tmp:
        path=Path(tmp)/"prompt.txt";path.write_text(prompt);path.chmod(0o600)
        cmd=[str(exe),"--offline","-m",str(model),"-f",str(path),"-n","128","-c","2048","-t",str(min(4,max(1,(os.cpu_count() or 1)//2))),"-ngl","0","--single-turn","--no-display-prompt","--no-show-timings","--color","off"]
        env={"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":tmp,"LANG":"C.UTF-8"}
        r=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120,check=True,env=env,cwd=tmp)
    answer=r.stdout.decode("utf-8",errors="replace").strip()
    if not answer:raise ValueError("O modelo não devolveu texto.")
    return "Resposta local experimental:\n"+answer[:12000]
