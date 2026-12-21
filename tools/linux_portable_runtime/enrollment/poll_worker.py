"""One bounded worker poll of the existing Windows coordinator; no second scheduler."""
import datetime,fcntl,json,os,subprocess,sys
from pathlib import Path
from matrix_grid_m2 import endpoint,read_key,worker_once
ROOT=Path(__file__).resolve().parent
def peer():
    result=subprocess.run(["tailscale","status","--json"],capture_output=True,check=True,timeout=10)
    matches=[p for p in json.loads(result.stdout).get("Peer",{}).values()
             if p.get("HostName","").lower()=="windows-01" and p.get("Online")]
    if len(matches)!=1:raise RuntimeError("coordinator unavailable or ambiguous")
    ips=[a for a in matches[0].get("TailscaleIPs",[]) if ":" not in a]
    if len(ips)!=1:raise RuntimeError("ambiguous coordinator IPv4")
    return endpoint(ips[0])
def record(result):
    data={"timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),**result}
    tmp=ROOT/"worker-status.json.tmp"
    tmp.write_text(json.dumps(data,sort_keys=True)+"\n")
    os.replace(tmp,ROOT/"worker-status.json")
    print(json.dumps(data,sort_keys=True),flush=True)
def main():
    os.umask(0o077)
    with (ROOT/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return 0
        if (ROOT/"PAUSE_WORKER").exists():
            record({"status":"paused"});return 0
        try:
            result=worker_once(peer(),9443,ROOT/"ca.pem",read_key(ROOT/"linux-01.hmac"),"linux-01",ROOT/"work",
                               compiler=Path("/usr/bin/clang"),client_cert=ROOT/"client.pem",client_key=ROOT/"client.key")
            record(result);return 0
        except Exception as exc:
            record({"status":"deferred","error_class":type(exc).__name__})
            return 1
if __name__=="__main__":sys.exit(main())
