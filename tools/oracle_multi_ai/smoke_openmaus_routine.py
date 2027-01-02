#!/usr/bin/env python3
"""Native local OpenMausBot smoke in a disposable isolated data directory."""
import json, os, secrets, socket, subprocess, tempfile, threading, time, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from pathlib import Path
import webui_gateway as gateway

ROOT=Path(__file__).resolve().parents[1]
INSTALL=ROOT/"openmaus-windows-eval-01225"
NODE=Path(r"C:\Program Files\nodejs\node.exe")
CLI=INSTALL/"node_modules"/"openmausbot"/"cli.js"
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))

class ProbeHandler(gateway.Handler):
    def send_json(self,obj,status=200):
        print("GATEWAY_HTTP",self.command,self.path.split("?")[0],status,flush=True)
        super().send_json(obj,status)

status_calls=[]
original_respond=gateway.respond
def inspect_respond(model,prompt,cap):
    if model=="oracle-grid-status":status_calls.append(time.monotonic())
    return original_respond(model,prompt,cap)
gateway.respond=inspect_respond

original_parse=gateway.parse_request
def inspect_parse(obj):
    try:return original_parse(obj)
    except (ValueError,TypeError,KeyError) as e:
        print("GATEWAY_FORMAT_REJECT",type(e).__name__,str(e)[:100],flush=True);raise
gateway.parse_request=inspect_parse

def main():
    if not NODE.is_file() or not CLI.is_file():raise RuntimeError("installed_package_missing")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="maus-smoke-",dir=INSTALL) as temp, ThreadingHTTPServer(("127.0.0.1",0),ProbeHandler) as s:
        folder=Path(temp);data=folder/"data";data.mkdir()
        home=folder/"home";home.mkdir()
        local=home/"local";local.mkdir();app=home/"app";app.mkdir()
        s.token=secrets.token_urlsafe(32)
        t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        provider="http://127.0.0.1:"+str(s.server_port)+"/v1"
        config={"instances":{"oracle-eval":{"driver":"openai-compat","displayName":"Oracle read-only eval",
                  "environment":{"ORACLE_TEST_KEY":s.token},
                  "config":{"url":provider,"apiKeyEnv":"ORACLE_TEST_KEY","model":"oracle-grid-status","tools":False}}},
                "mcpServers":{"oracle-snapshot":{"command":str(NODE),"args":[str(INSTALL/"openmaus_snapshot_mcp.js")]}},
                "features":{"claudeUserMcp":False}}
        (data/"config.json").write_text(json.dumps(config),encoding="utf-8")
        env={k:v for k,v in os.environ.items() if k.upper() in ("SYSTEMROOT","WINDIR","SYSTEMDRIVE","COMSPEC","PATH","PATHEXT","PROCESSOR_ARCHITECTURE","NUMBER_OF_PROCESSORS","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMDATA","TEMP","TMP","OS","USERNAME","USERDOMAIN")}
        env.update(HOME=str(home),USERPROFILE=str(home),APPDATA=str(app),LOCALAPPDATA=str(local),NO_PROXY="127.0.0.1,localhost")
        base="http://127.0.0.1:"+str(port)
        childlog=(folder/"serve.log").open("wb");p=None
        def cli(args,timeout=20):
            r=subprocess.run([str(NODE),str(CLI),*args,"--url",base,"--json"],env=env,cwd=folder,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW)
            return r
        try:
            p=subprocess.Popen([str(NODE),str(CLI),"serve","--local","--no-open","--no-pair","--port",str(port),"--data-dir",str(data)],cwd=folder,env=env,stdout=childlog,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            deadline=time.monotonic()+70
            while time.monotonic()<deadline and p.poll() is None:
                try:
                    with OPENER.open(base+"/api/health",timeout=2) as r:
                        if r.status==200:break
                except (OSError,ValueError):pass
                time.sleep(2)
            else:
                print("OPENMAUS_START_DEFERRED",p.poll(),flush=True)
                childlog.flush()
                for line in (folder/"serve.log").read_text(encoding="utf-8",errors="replace")[-8000:].splitlines()[-12:]:
                    if any(k in line.lower() for k in ("error","failed","exception","sandbox")):print(line.replace(s.token,"[redacted]")[:180],flush=True)
                return 2
            print("OPENMAUS_NATIVE_HEALTH_PASS",flush=True)
            result=cli(["doctor"],timeout=30)
            print("OPENMAUS_DOCTOR_EXIT",result.returncode,flush=True)
            models=cli(["models","oracle-eval"])
            print("OPENMAUS_MODEL_LIST_EXIT",models.returncode,"oracle_status_visible","oracle-grid-status" in models.stdout,flush=True)
            if models.returncode!=0 or "oracle-grid-status" not in models.stdout:
                print("OPENMAUS_CONFIG_OR_AUTH_DEFERRED",flush=True);return 3
            # The entire workspace is disposable. Explicitly turn all computer/browser
            # access off; the provider itself accepts no tools or external endpoint.
            team={"version":1,"teams":[{"name":"Oracle routine eval","prune":False}],
                  "bots":[{"name":"Oracle Smoke","team":"Oracle routine eval","model":"oracle-eval/oracle-grid-status",
                           "approval":"ask","computer":"off","browser":False}],
                  "routines":[{"name":"Synthetic status check","bot":"Oracle Smoke","schedule":{"type":"cron","expression":"* * * * *","timeZone":"Europe/Lisbon"},"prompt":"estado do GRID","enabled":True,"overlap":"skip","sameConversation":False,"runOn":"maus","timeoutMinutes":5}]}
            spec=folder/"team.json";spec.write_text(json.dumps(team),encoding="utf-8")
            dry=cli(["team","apply",str(spec),"--dry-run"],timeout=25)
            print("OPENMAUS_ROUTINE_DRY_RUN_EXIT",dry.returncode,flush=True)
            if dry.returncode!=0:
                print("DRY_RUN_DIAG",(dry.stderr+" "+dry.stdout).replace(s.token,"[redacted]")[:600],flush=True);return 4
            before=len(status_calls)
            apply=cli(["team","apply",str(spec)],timeout=25)
            print("OPENMAUS_ROUTINE_APPLY_EXIT",apply.returncode,flush=True)
            if apply.returncode!=0:
                print("APPLY_DIAG",(apply.stderr+" "+apply.stdout).replace(s.token,"[redacted]")[:600],flush=True);return 5
            deadline=time.monotonic()+80
            while time.monotonic()<deadline and len(status_calls)<=before and p.poll() is None:time.sleep(2)
            ran=len(status_calls)>before
            print("OPENMAUS_ROUTINE_LIVE_CALL",ran,flush=True)
            if not ran:return 6
            time.sleep(4)
            history=cli(["threads","list","Oracle Smoke"],timeout=15)
            messages=cli(["messages","Oracle Smoke"],timeout=15)
            reply=messages.stdout.lower()
            passed=history.returncode==0 and messages.returncode==0 and ("sem infer" in reply or "oracle grid" in reply)
            print("OPENMAUS_ROUTINE_HISTORY",history.returncode,messages.returncode,"verified",passed,flush=True)
            return 0 if passed else 7
        except subprocess.TimeoutExpired:
            print("OPENMAUS_NATIVE_TIMEOUT",flush=True);return 6
        finally:
            if p is not None and p.poll() is None:
                # only the dedicated test child and its descendants
                subprocess.run(["taskkill","/PID",str(p.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
                p.wait(15)
            childlog.close();s.shutdown();t.join()
if __name__=="__main__":raise SystemExit(main())
