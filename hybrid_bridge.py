"""Explicit synthetic provider probes; never send repository or chat data."""
import argparse, json, os, re, time, subprocess, urllib.error, urllib.request, urllib.parse
from orchestrator import ROOT, MIN_FREE_GIB, atomic
from scheduler import disk_floor_ok

PUBLIC_TASK="Return only the integer result of 17 + 25."
PROVIDERS={
    "openai":{"env":"OPENAI_API_KEY","prefix":"gpt-"},
    "claude":{"env":"ANTHROPIC_API_KEY","prefix":"claude-"},
    "gemini":{"env":"GEMINI_API_KEY","prefix":"gemini-"},
    "gemini-interactions":{"env":"GEMINI_API_KEY","prefix":"gemini-"},
    "wolfram":{"env":"WOLFRAM_APP_ID","prefix":"short-answers"}
}
MAX_RESPONSE=65536

def status():
    from model_benchmarks import summary
    return {"local":"OLIE local first","chatgpt":"explicit chat handoff; separate OpenAI Responses synthetic API adapter; live unverified",
            "providers":{p:{"adapter":"synthetic probe implemented; live unverified",
                            "credential_source":v["env"],"credential_checked":False} for p,v in PROVIDERS.items()},
            "auto_external_transfer":False,"private_data_external":False,"automatic_spend":False,"live_synthetic_metrics":summary()}

def plan(data_class,task):
    if data_class not in ("local_only","private","public") or task not in ("development","research","review","math"):
        raise ValueError("Invalid classification or task")
    return {"first":"OLIE","task":task,"data_class":data_class,
            "external_candidates":["ChatGPT","Claude","Gemini"] if data_class=="public" else [],
            "disposition":"explicit reviewed consultation only" if data_class=="public" else "keep local; no API transfer",
            "automatic_transfer":False,"automatic_execution":False}

def request_for(provider,model,key):
    if provider not in PROVIDERS or not model.startswith(PROVIDERS[provider]["prefix"]) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,100}",model):
        raise ValueError("Explicit provider model identifier required")
    if not key or len(key)>4096 or any(c.isspace() for c in key):raise ValueError("Invalid credential")
    if provider=="wolfram":
        if model!="short-answers":raise ValueError("Only Short Answers synthetic probe")
        url="https://api.wolframalpha.com/v1/result?"+urllib.parse.urlencode({"appid":key,"i":"17 + 25"})
        return urllib.request.Request(url,method="GET")
    headers={"Content-Type":"application/json"}
    if provider=="openai":
        url="https://api.openai.com/v1/responses"
        headers["Authorization"]="Bearer "+key
        body={"model":model,"input":PUBLIC_TASK,"max_output_tokens":128,"store":False,"tools":[]}
    elif provider=="claude":
        url="https://api.anthropic.com/v1/messages"
        headers.update({"x-api-key":key,"anthropic-version":"2026-10-21"})
        body={"model":model,"max_tokens":128,"messages":[{"role":"user","content":PUBLIC_TASK}]}
    elif provider=="gemini-interactions":
        url="https://generativelanguage.googleapis.com/v1beta/interactions"
        headers["x-goog-api-key"]=key
        body={"model":model,"input":PUBLIC_TASK,"store":False,"generation_config":{"max_output_tokens":128}}
    else:
        url="https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent"
        headers["x-goog-api-key"]=key
        body={"contents":[{"parts":[{"text":PUBLIC_TASK}]}],"generationConfig":{"maxOutputTokens":128}}
    return urllib.request.Request(url,data=json.dumps(body).encode(),headers=headers,method="POST")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("Redirect blocked")

def decode(provider,body):
    if provider=="wolfram":return body.decode().strip()=="42" if isinstance(body,bytes) else body.strip()=="42"
    data=json.loads(body)
    if provider=="openai":
        if data.get("status")!="completed":return False
        text="".join(p.get("text","") for m in data.get("output",[]) if m.get("type")=="message" and m.get("role")=="assistant" for p in m.get("content",[]) if p.get("type")=="output_text")
    elif provider=="claude":
        parts=data.get("content",[])
        text="".join(p.get("text","") for p in parts if p.get("type")=="text")
    elif provider=="gemini-interactions":
        if data.get("status")!="completed":return False
        text="".join(p.get("text","") for s in data.get("steps",[]) if s.get("type")=="model_output" for p in s.get("content",[]) if p.get("type")=="text")
    else:
        candidates=data.get("candidates",[])
        parts=candidates[0].get("content",{}).get("parts",[]) if candidates else []
        text="".join(p.get("text","") for p in parts if not p.get("thought"))
    # External output is untrusted; only return an objective synthetic verdict.
    return text.strip()=="42"

def keychain_key(provider):
    account=provider if provider in ("openai","claude","wolfram") else "gemini"
    try:
        proc=subprocess.run(["/usr/bin/security","find-generic-password","-s","org.oraclegrid.community.api","-a",account,"-w"],capture_output=True,timeout=10,check=True)
        return proc.stdout.decode().strip()
    except (OSError,ValueError,subprocess.SubprocessError):return ""

def probe(provider,model,approved=False,opener=None,use_keychain=False):
    if not approved:return {"status":"approval_required","provider":provider,"network":False}
    if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):return {"status":"disk_gate","network":False}
    if provider not in PROVIDERS:raise ValueError("Unknown provider")
    key=keychain_key(provider) if use_keychain else os.environ.get(PROVIDERS[provider]["env"],"")
    if not key:return {"status":"credential_not_configured","provider":provider,"network":False}
    req=request_for(provider,model,key)
    opener=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    start=time.monotonic()
    try:
        with opener.open(req,timeout=15) as response:
            raw=response.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:raise ValueError("Oversized response")
        success=decode(provider,raw)
        return {"status":"validated_synthetic_answer" if success else "unexpected_answer",
                "provider":provider,"model":model,"elapsed_ms":round((time.monotonic()-start)*1000,1),"network":True}
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
        # Never print provider error bodies or request headers.
        return {"status":"request_failed","provider":provider,"error_type":type(exc).__name__,"network_attempted":True}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="cmd",required=True)
    s.add_parser("status")
    x=s.add_parser("plan");x.add_argument("--data-class",required=True);x.add_argument("--task",required=True)
    x=s.add_parser("probe");x.add_argument("provider",choices=PROVIDERS);x.add_argument("--model",required=True);x.add_argument("--approve-public-api-cost",action="store_true");x.add_argument("--keychain",action="store_true")
    x=s.add_parser("export");x.add_argument("--drive",required=True)
    a=p.parse_args(argv)
    if a.cmd=="status":result=status()
    elif a.cmd=="plan":result=plan(a.data_class,a.task)
    elif a.cmd=="probe":
        result=probe(a.provider,a.model,a.approve_public_api_cost,use_keychain=a.keychain)
        if result.get("network"):
            from model_benchmarks import record
            result["metrics_recorded"]=record(result)
    else:
        from pathlib import Path
        d=Path(a.drive).expanduser()
        if d.name!="XTREME Development Orchestrator" or not d.is_dir():raise ValueError("Dedicated Drive folder required")
        if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):raise ValueError("Disk reserve")
        result=status();atomic(d/"HYBRID-BRIDGE.md","# ORACLE Hybrid Bridge\n\n"+json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
