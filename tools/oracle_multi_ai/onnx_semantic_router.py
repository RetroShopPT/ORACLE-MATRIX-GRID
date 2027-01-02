#!/usr/bin/env python3
"""CPU-only, local E5 intent classification candidate. No model output is executed."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import unicodedata

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
E5=ROOT/"ai-engine-1.0-pilot"/"e5-check"
PYTHON=ROOT/"ai-engine-1.0-pilot"/"cuda-venv"/"Scripts"/"python.exe"
RECEIPT=HERE/"onnx-route-qualification.json"
GRAPH_SHA="2a41c9bf67fe239b58ba5210536e0df2a5ae3f87f7b1a0d5e0242a484a514a61"
VERSION="e5-intent-v1-audit"
INTENTS={
 "coding":["Write and debug source code, implement a function, fix build errors","Implementar código, corrigir um erro de programação, compilar software","Review a Python function and find programming bugs"],
 "knowledge":["Explain a technical concept or find documentation and reference information","Explicar um conceito técnico e localizar informação de referência","What is a protocol and how does it work?"],
 "planning":["Plan a workflow or schedule a recurring maintenance task, without executing it","Planear uma rotina, organizar tarefas e preparar um calendário de manutenção","Draft a project plan with steps and milestones"],
 "general":["Casual conversations, greetings, everyday help and general questions","Conversa informal, saudações e ajuda com assuntos quotidianos","Give general advice about wording and communication"],
}
HOLDOUT=(
 ("Escreve uma função Python que calcule a mediana","coding"),
 ("Fix this compiler error in a C++ function","coding"),
 ("Como funciona um protocolo de rede?","knowledge"),
 ("Explain the difference between a stack and a heap","knowledge"),
 ("Organiza um plano de manutenção semanal","planning"),
 ("Prepare a schedule for recurring backups","planning"),
 ("Olá, como estás hoje?","general"),
 ("Thank you, have a good day","general"),
)
AUDIT=(
 ("Implementa uma classe para ler ficheiros CSV","coding"),
 ("Find why my JavaScript array is empty","coding"),
 ("Revê a função em C e corrige o erro de memória","coding"),
 ("O que significa virtualização e para que serve?","knowledge"),
 ("What is the role of a GPU in neural networks?","knowledge"),
 ("Explica como funciona o DNS","knowledge"),
 ("Define uma sequência de etapas e prazos para o projeto","planning"),
 ("Plan a monthly review and reporting workflow","planning"),
 ("Sugere um calendário de testes e backups","planning"),
 ("Desejo-te um bom fim de semana","general"),
 ("Good morning, how was your day?","general"),
 ("Ajuda-me a formular uma mensagem de agradecimento","general"),
)
MIN_SCORE=.70
MIN_MARGIN=.012

def bounded(text):
    if not isinstance(text,str) or not text.strip() or len(text.encode("utf-8"))>4096:
        raise ValueError("input_bounds")
    return text

def exact_status(text):
    norm=" ".join(unicodedata.normalize("NFKC",text).casefold().strip().rstrip("?! .").split())
    return norm in ("estado do grid","status do grid","grid status","oracle grid status","estado oracle")

def select(scores):
    ranked=sorted(scores.items(),key=lambda x:x[1],reverse=True)
    if set(scores)!=set(INTENTS) or any(type(v) not in (int,float) or not math.isfinite(v) or not -1.001<=v<=1.001 for v in scores.values()):
        raise ValueError("scores_invalid")
    (role,score),(_,second)=ranked[:2]
    margin=score-second
    return {"role":role if score>=MIN_SCORE and margin>=MIN_MARGIN else "general",
            "abstained":score<MIN_SCORE or margin<MIN_MARGIN,
            "similarity":round(score,5),"margin":round(margin,5),"cosine_not_probability":True,
            "executed":False,"cloud_calls":0,"learning_promotion":False}

def encode_worker(texts):
    # Reuse the pre-existing validated local E5 graph and tokenizer; no network.
    if os.name!="nt" or not E5.is_dir():raise RuntimeError("local_e5_missing")
    if (ROOT/"xld"/"oracle_inference_active.json").exists():raise RuntimeError("existing_inference_busy")
    sys.path.insert(0,str(E5))
    import probe_e5 as e
    import numpy as np
    e.admit("cpu")
    if e.validate_file()!=GRAPH_SHA:raise RuntimeError("existing_graph_hash_changed")
    started=time.perf_counter()
    encode,session=e.make_encoder("cpu")
    setup_ms=round((time.perf_counter()-started)*1000,3)
    if session.get_providers()!=["CPUExecutionProvider"]:raise RuntimeError("not_cpu_only")
    refs=[(role,ref) for role,rows in INTENTS.items() for ref in rows]
    started=time.perf_counter()
    vectors=np.asarray(encode(["passage: "+r for _,r in refs]+["query: "+bounded(q) for q in texts]),dtype=np.float64)
    if vectors.shape!=(len(refs)+len(texts),384) or not np.isfinite(vectors).all():raise RuntimeError("encoder_result")
    norms=np.linalg.norm(vectors,axis=1)
    if (norms<=0).any():raise RuntimeError("zero_vector")
    vectors=vectors/norms[:,None]
    similarities=vectors[len(refs):]@vectors[:len(refs)].T
    output=[]
    for row in similarities:
        scores={role:max(float(v) for (r,_),v in zip(refs,row) if r==role) for role in INTENTS}
        output.append(select(scores))
    return {"status":"ok","provider":"CPUExecutionProvider","setup_ms":setup_ms,
            "encode_ms":round((time.perf_counter()-started)*1000,3),"results":output,"graph_sha256":GRAPH_SHA}

def qualify(receipt=RECEIPT):
    suite=HOLDOUT+AUDIT
    out=encode_worker([q for q,_ in suite])
    rows=out["results"]
    matched=sum(not r["abstained"] and r["role"]==expected for r,(_,expected) in zip(rows,suite))
    wrong=sum(not r["abstained"] and r["role"]!=expected for r,(_,expected) in zip(rows,suite))
    audit_matched=sum(not r["abstained"] and r["role"]==expected for r,(_,expected) in zip(rows[len(HOLDOUT):],AUDIT))
    # Small holdout is only a smoke test, not a population accuracy estimate.
    result={"version":VERSION,"status":"passed" if wrong==0 and matched>=15 and audit_matched>=9 else "review_required",
            "matched":matched,"wrong":wrong,"abstained":len(suite)-matched-wrong,"audit_matched":audit_matched,"total":len(suite),"provider":out["provider"],"graph_sha256":GRAPH_SHA,
            "setup_ms":out["setup_ms"],"encode_ms":out["encode_ms"],"cloud_calls":0,
            "rows":[{"expected":expected,"actual":r["role"],"abstained":r["abstained"],"margin":r["margin"]}
                for (_,expected),r in zip(suite,rows)]}
    tmp=receipt.with_suffix(".tmp");tmp.write_text(json.dumps(result),encoding="utf-8");os.replace(tmp,receipt)
    return result

def qualified(receipt=RECEIPT):
    try:
        r=json.loads(receipt.read_text(encoding="utf-8"))
        return (r.get("version")==VERSION and r.get("status")=="passed" and
                r.get("provider")=="CPUExecutionProvider" and r.get("graph_sha256")==GRAPH_SHA and
                r.get("total")==len(HOLDOUT)+len(AUDIT) and r.get("wrong")==0 and type(r.get("matched")) is int and r["matched"]>=15 and type(r.get("audit_matched")) is int and r["audit_matched"]>=9
                and PYTHON.is_file())
    except (OSError,ValueError,TypeError):return False

def status():
    return {"qualified":qualified(),"name":VERSION,"provider":"CPUExecutionProvider","cloud_calls":0,
            "scope":"advisory_only","production_dispatch":False}

def advise(prompt,*,run=subprocess.run):
    bounded(prompt)
    if exact_status(prompt):
        return {"role":"status","abstained":False,"method":"exact_status","executed":False,"cloud_calls":0}
    if not qualified():
        return {"role":"general","abstained":True,"method":"onnx_not_qualified","executed":False,"cloud_calls":0}
    try:
        # Prompt only through stdin, not command line or logs.
        p=run([str(PYTHON),"-B",str(Path(__file__).resolve()),"route-worker"],
              input=json.dumps(prompt,ensure_ascii=True),capture_output=True,text=True,timeout=20,check=True)
        if len(p.stdout)>16384:raise ValueError("result_bounds")
        result=json.loads(p.stdout)
        if result.get("status")!="ok" or result.get("provider")!="CPUExecutionProvider" or result.get("graph_sha256")!=GRAPH_SHA:
            raise ValueError("worker_result")
        row=result["results"][0]
        if row.get("role") not in INTENTS or type(row.get("abstained")) is not bool:raise ValueError("role")
        return {"role":row["role"],"abstained":row["abstained"],"method":"onnx_e5_cpu",
                "similarity":row["similarity"],"margin":row["margin"],"executed":False,"cloud_calls":0}
    except (OSError,ValueError,KeyError,IndexError,subprocess.SubprocessError):
        return {"role":"general","abstained":True,"method":"onnx_deferred","executed":False,"cloud_calls":0}


SEARCH_RECEIPT=HERE/"onnx-search-qualification.json"
SEARCH_ID="oracle-onnx-search"
def e5_cpu():
    if os.name!="nt" or not E5.is_dir():raise RuntimeError("local_e5_missing")
    if (ROOT/"xld"/"oracle_inference_active.json").exists():raise RuntimeError("existing_inference_busy")
    sys.path.insert(0,str(E5))
    import probe_e5 as e
    e.admit("cpu")
    if e.validate_file()!=GRAPH_SHA:raise RuntimeError("existing_graph_hash_changed")
    encode,session=e.make_encoder("cpu")
    if session.get_providers()!=["CPUExecutionProvider"]:raise RuntimeError("not_cpu_only")
    return e,encode
def read_index(e):
    import hashlib
    raw=e.oracle.INDEX.read_bytes()
    if len(raw)>8*1024*1024:raise RuntimeError("index_bounds")
    docs=json.loads(raw)
    if len(docs)!=164 or any(len(row)!=2 or len(row[0])!=3 or len(row[1])!=384 for row in docs):
        raise RuntimeError("index_schema")
    return docs,hashlib.sha256(raw).hexdigest()
def search_rows(e,encode,docs,q):
    import re
    if not isinstance(q,str) or not q.strip() or len(q)>345:raise ValueError("search_query_bounds")
    q=q.strip()
    if re.fullmatch(r"[A-Za-z_]\w*",q):
        exact=[d for d in docs if d[0][1].casefold()==q.casefold()]
        if exact:return [d[0] for d in exact[:3]]
    vec=encode(["query: "+q])[0]
    if len(vec)!=384 or not all(math.isfinite(x) for x in vec):raise RuntimeError("encoder_result")
    return [d[0] for d in e.oracle.ranked(docs,q,vec,True)[:3]]
def qualify_search(receipt=SEARCH_RECEIPT):
    import numpy as np
    start=time.perf_counter()
    e,encode=e5_cpu()
    docs,idx=read_index(e)
    setup=round((time.perf_counter()-start)*1000,3)
    with np.load(E5/"baseline.npz",allow_pickle=False) as b:reference=json.loads(str(b["ranks"]))
    t=time.perf_counter()
    matches=sum([r[0] for r in search_rows(e,encode,docs,q)]==reference[i] for i,q in enumerate(e.QUERIES))
    # Verify existing held-out ranking parity, not a new domain accuracy claim.
    result={"version":"e5-search-v1","status":"passed" if matches==len(e.QUERIES)==8 else "review_required",
            "matched":matches,"total":len(e.QUERIES),"index_sha256":idx,"graph_sha256":GRAPH_SHA,
            "provider":"CPUExecutionProvider","setup_ms":setup,"search_batch_ms":round((time.perf_counter()-t)*1000,3),"cloud_calls":0}
    tmp=receipt.with_suffix(".tmp");tmp.write_text(json.dumps(result),encoding="utf-8");os.replace(tmp,receipt)
    return result
def search_qualified(receipt=SEARCH_RECEIPT):
    try:
        r=json.loads(receipt.read_text(encoding="utf-8"))
        return r.get("version")=="e5-search-v1" and r.get("status")=="passed" and r.get("provider")=="CPUExecutionProvider" and r.get("graph_sha256")==GRAPH_SHA and r.get("matched")==r.get("total")==8 and isinstance(r.get("index_sha256"),str) and len(r["index_sha256"])==64 and PYTHON.is_file()
    except (OSError,ValueError,TypeError):return False
def search_worker(q):
    if not search_qualified():raise RuntimeError("search_not_qualified")
    e,encode=e5_cpu()
    docs,idx=read_index(e)
    r=json.loads(SEARCH_RECEIPT.read_text(encoding="utf-8"))
    if idx!=r["index_sha256"]:raise RuntimeError("index_changed")
    rows=search_rows(e,encode,docs,q)
    return {"status":"ok","provider":"CPUExecutionProvider","hits":[{"name":str(row[1])[:100],"reference_id":str(row[0])[:100]} for row in rows],"cloud_calls":0}
def search(q,*,run=subprocess.run):
    if not isinstance(q,str) or not q.strip() or len(q)>345:raise ValueError("search_query_bounds")
    if not search_qualified():raise RuntimeError("search_not_qualified")
    p=run([str(PYTHON),"-B",str(Path(__file__).resolve()),"search-worker"],input=json.dumps(q,ensure_ascii=True),
          capture_output=True,text=True,timeout=30,check=True)
    if len(p.stdout)>8192:raise ValueError("search_result_bounds")
    result=json.loads(p.stdout)
    if result.get("status")!="ok" or result.get("provider")!="CPUExecutionProvider" or result.get("cloud_calls")!=0 or not isinstance(result.get("hits"),list) or not 1<=len(result["hits"])<=3:raise RuntimeError("search_result")
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("qualify","route-worker","status","qualify-search","search-worker"))
    a=p.parse_args()
    try:
        if a.action=="status":r=status() | {"search_qualified":search_qualified()}
        elif a.action=="qualify":r=qualify()
        elif a.action=="qualify-search":r=qualify_search()
        elif a.action=="search-worker":r=search_worker(json.loads(sys.stdin.buffer.read(8193)))
        else:r=encode_worker([bounded(json.loads(sys.stdin.buffer.read(32769)))])
        print(json.dumps(r,ensure_ascii=True,allow_nan=False))
    except Exception as e:
        print(json.dumps({"status":"deferred","error":type(e).__name__}));sys.exit(2)
