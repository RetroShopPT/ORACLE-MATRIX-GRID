"""Fixed public target-specific teacher contracts; no automatic ingest or external calls."""
import argparse,json,hashlib,sys,os,time,urllib.request
from target_curriculum import LANGS,curriculum,semantic_pass,normalize
from external_teacher import extract
from hybrid_bridge import request_for,PROVIDERS as BRIDGE_PROVIDERS,NoRedirect,MAX_RESPONSE,keychain_key
from scheduler import disk_floor_ok
from orchestrator import ROOT,MIN_FREE_GIB
PROVIDERS=("openai","claude","gemini")
# Fixed independent public exercises. Never derive from repo or user private prompts.
TASKS={r["family"]:r for r in curriculum(20804)[1] if r["spec"][0]=="xor"}
def prepare(provider,model,lang,key):
    if provider not in PROVIDERS or lang not in TASKS:raise ValueError("fixed public task only")
    req=request_for(provider,model,key);body=json.loads(req.data);prompt=TASKS[lang]["prompt"]
    if provider=="openai":body["input"]=prompt
    elif provider=="claude":body["messages"]=[{"role":"user","content":prompt}]
    else:body["contents"]=[{"parts":[{"text":prompt}]}]
    return urllib.request.Request(req.full_url,data=json.dumps(body).encode(),headers=dict(req.header_items()),method="POST")
def plan(provider,model,lang,classification):
    if classification!="public":return {"status":"local_only","network":False}
    r=prepare(provider,model,lang,"synthetic-placeholder")
    return {"status":"review_required","provider":provider,"model":model,"language":lang,"public_prompt":TASKS[lang]["prompt"],"request_sha256":hashlib.sha256(r.data).hexdigest(),"network":False,"automatic_spend":False,"training_ingestion":False}
def review(provider,lang,response):
    if provider not in (*PROVIDERS,"chatgpt") or lang not in TASKS:raise ValueError("fixed public task only")
    ok=semantic_pass(lang,response,TASKS[lang]["spec"])
    return {"status":"semantic_candidate_review_required" if ok else "rejected","provider_claim":provider,"language":lang,"verified_pairs":65536 if ok else 0,"canonical_expression":normalize(lang,response) if ok else None,"native_validation_pending":True,"provider_provenance_verified":False,"license_review_required":True,"training_ingestion":False,"network":False}
def probe(provider,model,lang,classification,approved=False,opener=None,use_keychain=False):
    if classification!="public":return {"status":"local_only","network":False}
    if not approved:return {"status":"approval_required","network":False}
    if provider not in PROVIDERS or lang not in TASKS:raise ValueError("fixed public task only")
    if not disk_floor_ok(ROOT,MIN_FREE_GIB+.02):return {"status":"disk_gate","network":False}
    key=keychain_key(provider) if use_keychain else os.environ.get(BRIDGE_PROVIDERS[provider]["env"],"")
    if not key:return {"status":"credential_not_configured","network":False}
    req=prepare(provider,model,lang,key);opener=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect());t=time.monotonic()
    try:
        with opener.open(req,timeout=15) as result:raw=result.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:raise ValueError("oversized")
        data=review(provider,lang,extract(provider,raw));data.update({"network":True,"provider_response_received":True,"model":model,"elapsed_ms":round((time.monotonic()-t)*1000,1)});return data
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:return {"status":"request_failed","network_attempted":True,"error_type":type(e).__name__,"training_ingestion":False}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("plan","probe"):
        x=sub.add_parser(name);x.add_argument("--provider",choices=PROVIDERS,required=True);x.add_argument("--model",required=True);x.add_argument("--language",choices=LANGS,required=True);x.add_argument("--data-class",choices=["public","private","local_only"],required=True)
        if name=="probe":x.add_argument("--approve-public-api-cost",action="store_true");x.add_argument("--keychain",action="store_true")
    x=sub.add_parser("review");x.add_argument("--provider",choices=(*PROVIDERS,"chatgpt"),required=True);x.add_argument("--language",choices=LANGS,required=True)
    a=p.parse_args(argv)
    if a.cmd=="plan":d=plan(a.provider,a.model,a.language,a.data_class)
    elif a.cmd=="probe":d=probe(a.provider,a.model,a.language,a.data_class,a.approve_public_api_cost,use_keychain=a.keychain)
    else:d=review(a.provider,a.language,sys.stdin.read(101))
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
