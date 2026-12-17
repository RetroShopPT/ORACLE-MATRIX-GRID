"""Private/local-only native UI bridge, commands from stdin, no cloud or tools."""
import argparse, json, shutil, sqlite3, sys
from pathlib import Path
from contextlib import closing
GIB=1024**3
def respond(root, request):
    root=Path(root).resolve(strict=True)
    if not (root/"olie.py").is_file() or not (root/"olie_intelligence.py").is_file():
        raise ValueError("Checkout ORACLE inválido.")
    if not isinstance(request,dict):raise ValueError("Pedido inválido.")
    sys.path.insert(0,str(root))
    import olie,olie_intelligence as intel
    from oracle_chat import make_prompt,MODELS
    import interactive_chat as chat
    from conversation_memory import Profile, handle
    models=lambda:[x["name"] for x in intel.model_inventory()["candidates"] if x["name"] in MODELS and x["status"]=="candidate_metadata_only"]
    def projects():
        db=root/"state/olie/memory.sqlite3"
        if not db.is_file() or db.resolve()!=db:return []
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True,timeout=3)) as c:
            return [x[0] for x in c.execute("SELECT project FROM index_runs WHERE chunks>0 ORDER BY project LIMIT 100")]
    action=request.get("action")
    if action=="status":
        g=olie.guardian(True); small=chat.gate(); available=models()
        if chat.MODEL not in available:small={"allowed":False,"reasons":["Modelo geral não instalado."]}
        return {"models":available,"projects":projects(),"eligible":bool(g["allowed"]),"reasons":g["reasons"],"interactiveEligible":small["allowed"],"interactiveReasons":small["reasons"],"freeGiB":round(shutil.disk_usage(root).free/GIB,1)}
    if action!="ask":raise ValueError("Ação não autorizada.")
    choice=request.get("choice");q=request.get("question");mode=request.get("mode")
    if not isinstance(q,str) or not q.strip() or len(q)>700:raise ValueError("Pergunta inválida (máximo 700 caracteres).")
    if shutil.disk_usage(root).free<25*GIB:raise ValueError("Reserva mínima de 25 GiB.")
    if mode=="Pesquisa RAG":
        if choice not in projects() or len(q)>350:raise ValueError("Seleciona um projeto e limita a pergunta a 350 caracteres.")
        r=intel.retrieve(choice,q,"pt",False,3)
        lines=["Pesquisa lexical local — evidências, não resposta gerada."]
        for e in r["evidence"]:lines.append(f'[{e["id"]}] {e["path"]} | {e["commit"]}\n{e["excerpt"]}')
        if len(lines)==1:lines.append("Sem evidência relevante no índice.")
        return {"answer":"\n\n".join(lines),"generated":False}
    if mode!="Chat MLX" or choice not in models():raise ValueError("Seleciona um modelo local.")
    learned=handle(q,Profile())
    if learned is not None:return {"answer":learned,"generated":False,"deterministic":True}
    quick=chat.quick_reply(q)
    if quick is not None:return {"answer":quick,"generated":False,"deterministic":True}
    if choice==chat.MODEL:return chat.run(root,q,request.get("prior"))
    g=olie.guardian(True)
    if not g["allowed"]:return {"answer":"Inferência adiada pelo ORACLE: "+"; ".join(g["reasons"]),"generated":False}
    prior=request.get("prior")
    if not (isinstance(prior,list) and len(prior)==2 and all(isinstance(s,str) for s in prior)):prior=None
    r=olie.llm(choice,make_prompt(q,prior),128)
    return {"answer":r["output"].strip(),"generated":True}
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--runtime",required=True);a=parser.parse_args()
    try:
        raw=sys.stdin.buffer.read(16385)
        if len(raw)>16384:raise ValueError("Pedido demasiado grande.")
        print(json.dumps(respond(a.runtime,json.loads(raw)),ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"error":str(e)[:600]},ensure_ascii=False))
if __name__=="__main__":main()
