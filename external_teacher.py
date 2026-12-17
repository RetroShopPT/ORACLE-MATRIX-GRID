"""Reviewed public-only teacher response adapter. No automatic network or training ingestion."""
import argparse,json,hashlib,sys
from generated_code import verified
from hybrid_bridge import request_for,PROVIDERS as BRIDGE_PROVIDERS,NoRedirect,MAX_RESPONSE,keychain_key
import os,urllib.request,time
from scheduler import disk_floor_ok
from orchestrator import ROOT,MIN_FREE_GIB
TASKS={
 "pack_nibbles":{"prompt":"For unsigned x,y each 0..255, return only one C++ expression packing the low 4 bits of x above the low 4 bits of y. Use only x,y, decimal constants, &, |, ^, <<, >> and parentheses.","answer":"((x & 15) << 4) | (y & 15)"},
 "extract_bit":{"prompt":"For unsigned x,y each 0..255, return only one C++ expression extracting bit 6 of x as zero or one. Use only x,y, decimal constants, &, |, ^, <<, >> and parentheses.","answer":"(x >> 6) & 1"}
}
PROVIDERS=("openai","claude","gemini")
def prepare(provider,model,task,key):
    if provider not in PROVIDERS or task not in TASKS:raise ValueError("fixed public task only")
    req=request_for(provider,model,key)
    body=json.loads(req.data);prompt=TASKS[task]["prompt"]
    if provider=="openai":body["input"]=prompt
    elif provider=="claude":body["messages"]=[{"role":"user","content":prompt}]
    else:body["contents"]=[{"parts":[{"text":prompt}]}]
    import urllib.request
    return urllib.request.Request(req.full_url,data=json.dumps(body).encode(),headers=dict(req.header_items()),method="POST")
def plan(provider,model,task,data_class):
    if data_class!="public":return {"status":"local_only","network":False}
    r=prepare(provider,model,task,"synthetic-placeholder")
    return {"status":"review_required","provider":provider,"model":model,"task":task,"endpoint":r.full_url,"public_prompt":TASKS[task]["prompt"],"request_sha256":hashlib.sha256(r.data).hexdigest(),"network":False,"automatic_spend":False,"training_ingestion":False}
def review(provider,task,response):
    if provider not in (*PROVIDERS,"chatgpt") or task not in TASKS:raise ValueError("fixed public task only")
    expr=verified(response,TASKS[task]["answer"])
    return {"status":"semantic_candidate_review_required" if expr is not None else "rejected","provider_claim":provider,"task":task,"verified_pairs":65536 if expr is not None else 0,"canonical_expression":expr,"provider_provenance_verified":False,"training_ingestion":False,"license_review_required":True,"network":False}
def extract(provider,raw):
    d=json.loads(raw)
    if provider=="openai":
        if d.get("status")!="completed":return ""
        return "".join(p.get("text","") for m in d.get("output",[]) if m.get("type")=="message" and m.get("role")=="assistant" for p in m.get("content",[]) if p.get("type")=="output_text")
    if provider=="claude":
        return "".join(p.get("text","") for p in d.get("content",[]) if p.get("type")=="text")
    if provider=="gemini":
        candidates=d.get("candidates",[])
        return "".join(p.get("text","") for p in candidates[0].get("content",{}).get("parts",[]) if not p.get("thought")) if candidates else ""
    raise ValueError("provider")
def probe(provider,model,task,data_class,approved=False,opener=None,use_keychain=False):
    if data_class!="public":return {"status":"local_only","network":False}
    if not approved:return {"status":"approval_required","network":False}
    if provider not in PROVIDERS or task not in TASKS:raise ValueError("fixed public task only")
    if not disk_floor_ok(ROOT,MIN_FREE_GIB+.02):return {"status":"disk_gate","network":False}
    key=keychain_key(provider) if use_keychain else os.environ.get(BRIDGE_PROVIDERS[provider]["env"],"")
    if not key:return {"status":"credential_not_configured","network":False}
    req=prepare(provider,model,task,key)
    opener=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    t=time.monotonic()
    try:
        with opener.open(req,timeout=15) as result:raw=result.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:raise ValueError("oversized")
        data=review(provider,task,extract(provider,raw))
        # Live transport confirms provider response, not license or training permission.
        data.update({"network":True,"provider_response_received":True,"model":model,"elapsed_ms":round((time.monotonic()-t)*1000,1)})
        return data
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
        return {"status":"request_failed","network_attempted":True,"error_type":type(e).__name__,"training_ingestion":False}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="cmd",required=True)
    x=s.add_parser("plan");x.add_argument("--provider",choices=PROVIDERS,required=True);x.add_argument("--model",required=True);x.add_argument("--task",choices=TASKS,required=True);x.add_argument("--data-class",choices=["public","private","local_only"],required=True)
    x=s.add_parser("probe");x.add_argument("--provider",choices=PROVIDERS,required=True);x.add_argument("--model",required=True);x.add_argument("--task",choices=TASKS,required=True);x.add_argument("--data-class",choices=["public","private","local_only"],required=True);x.add_argument("--approve-public-api-cost",action="store_true");x.add_argument("--keychain",action="store_true")
    x=s.add_parser("review");x.add_argument("--provider",choices=(*PROVIDERS,"chatgpt"),required=True);x.add_argument("--task",choices=TASKS,required=True)
    a=p.parse_args(argv)
    if a.cmd=="plan":d=plan(a.provider,a.model,a.task,a.data_class)
    elif a.cmd=="probe":d=probe(a.provider,a.model,a.task,a.data_class,a.approve_public_api_cost,use_keychain=a.keychain)
    else:d=review(a.provider,a.task,sys.stdin.read(121))
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
