"""Read-only local host diagnostic adapter. No listener, enrollment or remote jobs."""
import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import tempfile

BOOLS=("tailscale_running","tailscale_ipv4_available","private_state_ready","certificate_bind_matches","listener_started","enrollment_performed","remote_jobs_started","storage_gate")
def sanitize(report, now=None):
    if report.get("schema")!="matrix-grid.host-doctor.v1":raise ValueError("unexpected report schema")
    if any(type(report.get(k)) is not bool for k in BOOLS):raise ValueError("unknown boolean metric")
    if any(report[k] for k in ("listener_started","enrollment_performed","remote_jobs_started")):raise ValueError("diagnostic unexpectedly claims operation")
    peers=report.get("peer_count"); space=report.get("free_gib")
    if type(peers) is not int or not 0<=peers<=100000 or type(space) not in (int,float) or not 0<=space<=10000000:raise ValueError("invalid metric")
    status=report.get("status")
    if status not in ("staged_not_enrolled","awaiting_local_preparation"):raise ValueError("unapproved status")
    return {"schema":"matrix-grid.studio.v1","observed_at":(now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),"status":status,"peer_count":peers,"free_gib":space,**{k:report[k] for k in BOOLS}}

def main():
    home=Path.home()
    root=home/"Developer/ORACLE-MATRIX-GRID"
    state=root/"state"
    if not state.is_dir() or state.is_symlink():raise SystemExit("ORACLE state unavailable")
    path=root/"tools/matrix_grid_host/grid_host.py"
    if not path.is_file() or path.is_symlink():raise SystemExit("reviewed GRID host unavailable")
    spec=importlib.util.spec_from_file_location("grid_host",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    # Only the existing local doctor routine, no preparation or network listener.
    report=sanitize(module.doctor(home/"Library/Application Support/ORACLE-Public/MatrixGrid-M2-CA"))
    output=state/"matrix-grid-studio.json"
    with tempfile.NamedTemporaryFile(mode="w",dir=state,delete=False) as f:
        name=f.name;json.dump(report,f,indent=2);f.write("\n")
    try:os.replace(name,output)
    finally:
        if os.path.exists(name):os.unlink(name)
    print(json.dumps(report,indent=2))

if __name__=="__main__":main()
