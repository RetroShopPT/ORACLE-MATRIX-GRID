"""Conservative single-job compilation admission; independent of ML training."""
import re
import subprocess
from orchestrator import MIN_FREE_GIB, GIB

HEADROOM_GIB = 0.25
MAX_SWAP_MIB = 4096
MAX_SWAP_GROWTH_MIB = 128
MIN_IDLE_PERCENT = 35

def read(args, timeout=3):
    try:
        return subprocess.run(args,capture_output=True,text=True,check=True,timeout=timeout).stdout
    except (OSError,subprocess.SubprocessError):
        return ""

def memory_state():
    # Userspace notification flags: 1 normal, 2 warning, 4 critical.
    level = read(["/usr/sbin/sysctl","-n","kern.memorystatus_vm_pressure_level"]).strip()
    swap = re.search(r"used\s*=\s*([\d.]+)([MG])",read(["/usr/sbin/sysctl","-n","vm.swapusage"]))
    return {"pressure": {"1":"normal","2":"warning","4":"critical"}.get(level,"unknown"),
            "swap_mib": float(swap[1])*(1024 if swap[2]=="G" else 1) if swap else None}

def sample():
    before=memory_state()
    values=re.findall(r"([\d.]+)% idle",read(["/usr/bin/top","-l","2","-s","1","-n","0"],5))
    after=memory_state()
    return {"pressure":after["pressure"] if before["pressure"]=="normal" else before["pressure"],
            "swap_mib":after["swap_mib"],"initial_swap_mib":before["swap_mib"],
            "cpu_idle_percent":float(values[-1]) if len(values)>=2 else None}

def evaluate(free_bytes, metrics, process_observation, build_processes):
    reasons=[]
    if free_bytes < (MIN_FREE_GIB+HEADROOM_GIB)*GIB: reasons.append("Insufficient disk headroom above 25 GiB floor")
    if metrics["pressure"]!="normal": reasons.append("Memory pressure not normal or unavailable")
    swap=metrics["swap_mib"]; initial=metrics["initial_swap_mib"]
    if swap is None or initial is None or max(swap,initial)>=MAX_SWAP_MIB: reasons.append("Swap unavailable or above 4 GiB safety cap")
    elif swap-initial>32: reasons.append("Swap growing during CPU sample")
    idle=metrics["cpu_idle_percent"]
    if idle is None or idle<MIN_IDLE_PERCENT: reasons.append("Insufficient measured CPU idle capacity")
    if not process_observation: reasons.append("Build process observation unavailable")
    if build_processes: reasons.append("Existing build tools observed")
    return {"status":"blocked" if reasons else "eligible_for_review","max_jobs":0 if reasons else 1,
            "reasons":reasons,"metrics":metrics,"min_free_gib":MIN_FREE_GIB,"headroom_gib":HEADROOM_GIB,
            "mode":"serial_compilation_only"}

def runtime_ok(baseline_swap):
    current=memory_state()
    swap=current["swap_mib"]
    return (baseline_swap is not None and current["pressure"]=="normal" and swap is not None
            and swap<MAX_SWAP_MIB and swap-baseline_swap<MAX_SWAP_GROWTH_MIB)
