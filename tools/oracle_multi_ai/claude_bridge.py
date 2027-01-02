#!/usr/bin/env python3
"""Read-only readiness bridge for the official Claude Code subscription client.

Status is read-only. Only a separate, explicitly authorized local CLI command
can perform a bounded subscription task. No HTTP proxy, automatic dispatch,
credential copying, API billing, or fast mode.
"""
import argparse, datetime as dt, json, os, subprocess, tempfile, sys, re
from pathlib import Path
SCHEMA="oracle-claude-readiness-v1"
PLANS={"pro","max","ultra","team","enterprise"}
METHODS={"claude.ai","claudeai","oauth"}
SMOKE_SCHEMA="oracle-claude-smoke-v1"
SMOKE_MARKER="ORACLE_CLAUDE_OK"
SMOKE_PROMPT="Synthetic connection verification. Reply exactly ORACLE_CLAUDE_OK and nothing else."
MAX_PROMPT=2048
MAX_RESULT=4096
PRIVATE=re.compile(r'(?i)\b(?:api[_ -]?key|password|secret|access[_ -]?token|bearer)\s*[:=]|-----BEGIN [^-]+PRIVATE KEY-----')
def client_dir():
    return Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share"))/"OracleMultiAI"/"claude-client"
def binary(root):
    if os.name=="nt":return root/"node_modules"/"@anthropic-ai"/"claude-code-win32-x64"/"claude.exe"
    return Path.home()/".local"/"bin"/"claude"
def receipt_path(root):return root/"oracle-readiness.json"
def status(root=None):
    root=client_dir() if root is None else Path(root)
    s=dict(installed=binary(root).is_file(),auth_checked=False,logged_in=False,plan_eligible=False,plan=None,verified_at=None,automatic_dispatch=False,external_api_calls=0,smoke_passed=False,smoke_verified_at=None)
    try:
        p=receipt_path(root)
        if p.is_symlink() or p.stat().st_size>2048:return s
        r=json.loads(p.read_text(encoding="utf-8"))
        if set(r)!={"schema","logged_in","plan_eligible","plan","verified_at"} or r["schema"]!=SCHEMA or type(r["logged_in"]) is not bool or type(r["plan_eligible"]) is not bool or r["plan"] not in PLANS|{None}:return s
        if r["plan_eligible"] and (not r["logged_in"] or r["plan"] not in PLANS):return s
        stamp=dt.datetime.fromisoformat(r["verified_at"])
        if stamp.tzinfo is None or not dt.timedelta(seconds=-30)<=dt.datetime.now(dt.timezone.utc)-stamp<=dt.timedelta(hours=24):return s
        s.update(auth_checked=True,logged_in=r["logged_in"],plan_eligible=r["plan_eligible"],plan=r["plan"],verified_at=stamp.isoformat())
    except (OSError,ValueError,TypeError,KeyError):pass
    if not s["installed"]:s.update(auth_checked=False,logged_in=False,plan_eligible=False,plan=None,verified_at=None)
    try:
        p=root/"oracle-smoke-result.json"
        if not p.is_symlink() and p.stat().st_size<=1024:
            r=json.loads(p.read_text(encoding="utf-8"))
            stamp=dt.datetime.fromisoformat(r["verified_at"])
            if set(r)=={"schema","passed","verified_at"} and r["schema"]==SMOKE_SCHEMA and r["passed"] is True and stamp.tzinfo is not None and stamp<=dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=30) and s["installed"]:
                s.update(smoke_passed=True,smoke_verified_at=stamp.isoformat())
    except (OSError,ValueError,TypeError,KeyError):pass
    return s
def normalize(x):
    if not isinstance(x,dict):raise ValueError("invalid_auth_status")
    logged=x.get("loggedIn") is True
    raw=x.get("subscriptionType")
    plan=raw.lower() if isinstance(raw,str) and raw.lower() in PLANS else None
    method=x.get("authMethod")
    eligible=logged and isinstance(method,str) and method.lower() in METHODS and plan in PLANS
    return dict(schema=SCHEMA,logged_in=logged,plan_eligible=eligible,plan=plan if logged else None,verified_at=dt.datetime.now(dt.timezone.utc).isoformat())
def write_receipt(root,r):
    fd,tmp=tempfile.mkstemp(prefix=".claude-readiness-",dir=root)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(r,f,ensure_ascii=True); f.flush();os.fsync(f.fileno())
        os.replace(tmp,receipt_path(root))
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def env_for(root):
    allowed={"SYSTEMROOT","WINDIR","SYSTEMDRIVE","COMSPEC","TEMP","TMP","USERPROFILE","LOCALAPPDATA","APPDATA","PROGRAMDATA","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMW6432","HOMEDRIVE","HOMEPATH","USERNAME","USERDOMAIN","NUMBER_OF_PROCESSORS","PROCESSOR_ARCHITECTURE","OS","HOME","USER","LOGNAME","LANG","LC_ALL","XDG_RUNTIME_DIR"}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed}
    windir=env.get("SYSTEMROOT",env.get("SystemRoot",env.get("WINDIR",env.get("windir","C:\\Windows"))))
    env["PATH"]=os.pathsep.join([str(Path(windir)/"System32"),windir]) if os.name=="nt" else os.defpath
    env["CLAUDE_CONFIG_DIR"]=str(root/"auth-home")
    env["DISABLE_UPDATES"]="1";env["DISABLE_AUTOUPDATER"]="1"
    env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"]="1"
    return env
def check(root=None,runner=subprocess.run):
    root=client_dir() if root is None else Path(root)
    if not binary(root).is_file() or not (root/"auth-home").is_dir():raise ValueError("dedicated_client_missing")
    # Only the vendor's official auth-status command, never chat or auth login.
    kwargs=dict(cwd=str(root),env=env_for(root),stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=15)
    if os.name=="nt":kwargs["creationflags"]=subprocess.CREATE_NO_WINDOW
    r=runner([str(binary(root)),"auth","status","--json"],**kwargs)
    if len(r.stdout)>32768:raise ValueError("status_bounds")
    parsed=normalize(json.loads(r.stdout))
    if r.returncode not in (0,1) or (r.returncode!=0 and parsed["logged_in"]):raise ValueError("auth_status_unconfirmed")
    write_receipt(root,parsed)
    return status(root)
def command(root,prompt):
    return [str(binary(root)),"--print","--safe-mode","--disable-slash-commands",
        "--strict-mcp-config","--mcp-config",json.dumps({"mcpServers":{}}),
        "--tools","","--permission-mode","plan","--no-session-persistence",
        "--setting-sources","","--settings",json.dumps({"fastMode":False}),
        "--model","haiku","--output-format","json","--system-prompt",
        "Answer the reviewed synthetic or public coding question briefly. Do not use tools, access files, or disclose private data.",
        "--",prompt]

def proposal(prompt,*,confirm_included_plan=False,reviewed_public=False,root=None,runner=subprocess.run,auth_check=check):
    # Independent operator confirmation is required for every invocation.
    # The CLI auth status cannot establish the billing setting, so never
    # infer that credit purchases are disabled from an OAuth login alone.
    if confirm_included_plan is not True or reviewed_public is not True:
        raise ValueError("explicit_plan_and_public_review_required")
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode("utf-8"))>MAX_PROMPT or PRIVATE.search(prompt):
        raise ValueError("prompt_bounds_or_sensitive")
    root=client_dir() if root is None else Path(root)
    if auth_check(root)["plan_eligible"] is not True:raise ValueError("subscription_unconfirmed")
    # Exclusive per-client task lock. Crash leaves it closed for operator review.
    lock=root/"oracle-claude-task.lock"
    fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    os.close(fd)
    try:
        with tempfile.TemporaryDirectory(prefix="oracle-claude-public-") as cwd:
            kw=dict(cwd=cwd,env=env_for(root),stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=60)
            if os.name=="nt":kw["creationflags"]=subprocess.CREATE_NO_WINDOW
            r=runner(command(root,prompt),**kw)
        if r.returncode!=0 or len(r.stdout)>65536:raise ValueError("cli_deferred")
        x=json.loads(r.stdout)
        if x.get("is_error") is not False or x.get("subtype")!="success" or not isinstance(x.get("result"),str) or not 1<=len(x["result"])<=MAX_RESULT:
            raise ValueError("unverified_result")
        return {"status":"proposal","answer":x["result"],"review_required":True,"automatic_dispatch":False,"api_key_used":False,"fast_mode":False}
    finally:lock.unlink()

def smoke(*,confirm_included_plan=False,root=None,send=proposal):
    if confirm_included_plan is not True:raise ValueError("explicit_plan_confirmation_required")
    root=client_dir() if root is None else Path(root)
    # One real qualification attempt in this profile, even when it fails.
    attempt=root/"oracle-smoke-attempt.json"
    fd=os.open(attempt,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump({"schema":SMOKE_SCHEMA,"attempted_at":dt.datetime.now(dt.timezone.utc).isoformat()},f)
    result=send(SMOKE_PROMPT,confirm_included_plan=True,reviewed_public=True,root=root)
    if result.get("answer","").strip()!=SMOKE_MARKER:raise ValueError("smoke_marker_mismatch")
    receipt={"schema":SMOKE_SCHEMA,"passed":True,"verified_at":dt.datetime.now(dt.timezone.utc).isoformat()}
    fd,tmp=tempfile.mkstemp(prefix=".claude-smoke-",dir=root)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(receipt,f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,root/"oracle-smoke-result.json")
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return status(root)

def message(s):
    return ("[Oracle Claude Code — estado de tarefa, sem inferência]\n"
        "Cliente oficial instalado: "+str(s["installed"])+"; autenticação verificada: "+str(s["auth_checked"])+
        "; sessão confirmada: "+str(s["logged_in"])+"; subscrição elegível confirmada: "+str(s["plan_eligible"])+
        "; teste de comunicação aprovado: "+str(s.get("smoke_passed",False))+". Esta opção não envia mensagens ao Claude, não executa comandos e não ativa APIs ou compras. "
        "A autorização de uma tarefa de programação será feita separadamente.")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("status","check","smoke","review"));p.add_argument("--confirm-included-plan",action="store_true");p.add_argument("--reviewed-public",action="store_true");a=p.parse_args()
    try:
        if a.action=="smoke":out=smoke(confirm_included_plan=a.confirm_included_plan)
        elif a.action=="review":out=proposal(sys.stdin.buffer.read(MAX_PROMPT+1).decode("utf-8"),confirm_included_plan=a.confirm_included_plan,reviewed_public=a.reviewed_public)
        else:out=check() if a.action=="check" else status()
        print(json.dumps(out,ensure_ascii=True));return 0
    except Exception as e:print("CLAUDE_TASK_DEFERRED",type(e).__name__,str(e) if isinstance(e,ValueError) and str(e) in {"explicit_plan_and_public_review_required","prompt_bounds_or_sensitive","subscription_unconfirmed","cli_deferred","unverified_result","explicit_plan_confirmation_required","smoke_marker_mismatch","dedicated_client_missing"} else "");return 2
if __name__=="__main__":raise SystemExit(main())
