#!/usr/bin/env python3
"""Official plan-backed Codex coding-task qualification; never an API proxy."""
import argparse, datetime as dt, json, os, re, subprocess, tempfile
from pathlib import Path
VERSION="0.180.0"
RECEIPT_SCHEMA="oracle-codex-qualification-v1"
TASK="Synthetic coding check: what is the integer value of Python len('oracle')*7? Reply exactly ORACLE_CODEX_CHECK:42. Do not access files, run commands, use any tool or web search."
EXPECTED="ORACLE_CODEX_CHECK:42"
STATES={"not_qualified","running","qualified","deferred"}
def client_dir():
    return Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share"))/"OracleMultiAI"/"codex-client"
def binary(root):
    # Pinned official npm platform binary, not a user-provided executable or shell.
    return root/"node_modules"/"@openai"/"codex-win32-x64"/"vendor"/"x86_64-pc-windows-msvc"/"bin"/"codex.exe"
def receipt_path(root): return root/"oracle-qualification.json"
def status(root=None):
    root=client_dir() if root is None else Path(root)
    s=dict(installed=binary(root).is_file(),qualification="not_qualified",auth_verified=False,verified_at=None,api_key_mode=False,automatic_dispatch=False)
    try:
        p=receipt_path(root)
        if p.is_symlink() or p.stat().st_size>2048:return s
        r=json.loads(p.read_text(encoding="utf-8"))
        if set(r)!={"schema","state","auth_verified","verified_at"} or r["schema"]!=RECEIPT_SCHEMA or r["state"] not in STATES or type(r["auth_verified"]) is not bool:return s
        stamp=dt.datetime.fromisoformat(r["verified_at"])
        if stamp.tzinfo is None or stamp>dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=30):return s
        s.update(qualification=r["state"],auth_verified=r["auth_verified"],verified_at=stamp.isoformat())
    except (OSError,ValueError,TypeError,KeyError):pass
    if not s["installed"]:s.update(qualification="not_qualified",auth_verified=False,verified_at=None)
    return s
def write_receipt(root,state,auth_verified):
    r=dict(schema=RECEIPT_SCHEMA,state=state,auth_verified=auth_verified,verified_at=dt.datetime.now(dt.timezone.utc).isoformat())
    fd,p=tempfile.mkstemp(prefix=".codex-receipt-",dir=root)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(r,f);f.flush();os.fsync(f.fileno())
        os.replace(p,receipt_path(root))
    finally:
        if os.path.exists(p):os.unlink(p)
def isolated_env(root):
    # Keep only OS essentials. No provider keys, custom API endpoints, proxies,
    # inherited integration tokens, or arbitrary process configuration.
    allowed={"SYSTEMROOT","WINDIR","SYSTEMDRIVE","COMSPEC","TEMP","TMP","USERPROFILE","LOCALAPPDATA","APPDATA","PROGRAMDATA","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMW6432","HOMEDRIVE","HOMEPATH","USERNAME","USERDOMAIN","NUMBER_OF_PROCESSORS","PROCESSOR_ARCHITECTURE","OS"}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed}
    windir=env.get("SystemRoot",env.get("SYSTEMROOT",r"C:\Windows"))
    env["PATH"]=os.pathsep.join([str(Path(windir)/"System32"),str(Path(windir)/"System32"/"WindowsPowerShell"/"v1.0"),windir])
    env["CODEX_HOME"]=str(root/"auth-home")
    return env
def exec_args(exe,workspace):
    return [str(exe),"-a","never","exec","--sandbox","read-only","--ignore-user-config","--skip-git-repo-check","--ephemeral","--web-search","disabled","--no-read-memories","--no-subagents","--disable","shell_tool","--disable","shell_snapshot","--disable","hooks","--disable","skill_mcp_dependency_install","--effort","low","--json","--cd",str(workspace),TASK]
def verify_events(raw):
    if len(raw)>250000:raise ValueError("output_bounds")
    final=[];completed=False
    for line in raw.splitlines():
        if not line.strip():continue
        obj=json.loads(line)
        typ=obj.get("type")
        if typ in ("error","turn.failed"):raise ValueError("turn_failed")
        if typ in ("item.started","item.updated","item.completed"):
            item=obj.get("item",{})
            if item.get("type") not in ("reasoning","agent_message"):raise ValueError("unexpected_tool_or_item")
            if typ=="item.completed" and item["type"]=="agent_message":final.append(item.get("text"))
        if typ=="turn.completed":completed=True
    if not completed or final!=[EXPECTED]:raise ValueError("unexpected_answer")
def qualify(root=None,*,allow_plan=False,runner=subprocess.run):
    root=client_dir() if root is None else Path(root)
    if not allow_plan:raise ValueError("explicit_plan_usage_required")
    if os.name!="nt" or not binary(root).is_file() or not (root/"auth-home").is_dir():raise ValueError("official_windows_client_missing")
    # One explicit synthetic qualification only. No recurring dispatch/retry.
    lock=root/"oracle-qualification.lock"
    with lock.open("x",encoding="ascii"):pass
    auth=False
    try:
        if receipt_path(root).exists():raise ValueError("existing_receipt_requires_review")
        env=isolated_env(root);exe=binary(root)
        with tempfile.TemporaryDirectory(prefix="oracle-codex-empty-",dir=root) as work:
            args=dict(cwd=work,env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding="utf-8",errors="replace",creationflags=subprocess.CREATE_NO_WINDOW)
            version=runner([str(exe),"--version"],timeout=10,**args)
            if version.returncode!=0 or version.stdout.strip()!="codex-cli "+VERSION:raise ValueError("version_not_pinned")
            login=runner([str(exe),"login","status"],timeout=15,**args)
            if login.returncode!=0 or not re.search(r"(?im)^Logged in using ChatGPT\s*$",login.stdout+"\n"+login.stderr):raise ValueError("chatgpt_login_required")
            auth=True;write_receipt(root,"running",auth)
            turn=runner(exec_args(exe,work),timeout=120,**args)
            if turn.returncode!=0:raise ValueError("turn_not_completed")
            verify_events(turn.stdout)
            write_receipt(root,"qualified",auth)
    except BaseException:
        # Never publish prompt responses, credentials or raw CLI logs.
        if not receipt_path(root).exists() or status(root)["qualification"]=="running":write_receipt(root,"deferred",auth)
        raise
    finally:
        lock.unlink(missing_ok=True)
    return status(root)
def message(s):
    return ("[Oracle Codex — estado de tarefa, sem inferência neste WebUI]\n"
        "Cliente oficial instalado: "+str(s["installed"])+"; validação: "+s["qualification"]+
        "; login ChatGPT verificado no último teste: "+str(s["auth_verified"])+
        ". A execução de tarefas de programação exige autorização fora do WebUI. "
        "Não encaminha mensagens, não utiliza uma chave API, não ativa compras nem tarefas recorrentes.")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("status","qualify"));p.add_argument("--allow-plan-usage",action="store_true");a=p.parse_args()
    try:
        result=status() if a.action=="status" else qualify(allow_plan=a.allow_plan_usage)
        print(json.dumps(result,ensure_ascii=True));return 0
    except Exception as e:
        print("CODEX_QUALIFICATION_DEFERRED",type(e).__name__)
        return 2
if __name__=="__main__":raise SystemExit(main())
