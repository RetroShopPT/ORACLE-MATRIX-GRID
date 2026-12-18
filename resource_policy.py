"""Mobile-aware admission and advisory MATRIX GRID placement (stdlib only)."""
import math
import platform
import re
import subprocess
import time

IDLE_SECONDS = 300
MAX_AGE_SECONDS = 120
MAC_MODEL_RESERVE_GIB = 50
ROLES = {"windows_compute": "Windows", "linux_compute": "Linux",
         "pi_service": "Linux", "mac_mobile": "Darwin"}
WORKLOADS = {
    "coordination": ("pi_service", "linux_compute", "windows_compute"),
    "monitoring": ("pi_service", "linux_compute", "windows_compute"),
    "backup": ("pi_service", "linux_compute", "windows_compute"),
    "embedding": ("windows_compute", "linux_compute", "mac_mobile"),
    "inference": ("windows_compute", "linux_compute", "mac_mobile"),
    "training": ("windows_compute", "linux_compute", "mac_mobile"),
    "build": ("windows_compute", "linux_compute", "mac_mobile"),
    "fpga": ("linux_compute", "windows_compute", "mac_mobile"),
    "apple": ("mac_mobile",),
}
def read(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=3, check=True)
        return p.stdout
    except (OSError, subprocess.SubprocessError):
        return ""
def parse_power(raw):
    match = re.search(r"Now drawing from ['\"]([^'\"]+)['\"]", raw)
    return {"AC Power":"ac", "Battery Power":"battery"}.get(match[1], "unknown") if match else "unknown"
def parse_idle(raw):
    match = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', raw)
    return int(match[1]) / 1e9 if match else None
def mobile_admission(power, idle_seconds):
    reasons = []
    if power != "ac":
        reasons.append("Mobile Mac requires observed AC power for background compute")
    if type(idle_seconds) not in (int,float) or not math.isfinite(idle_seconds) or idle_seconds < IDLE_SECONDS:
        reasons.append("Mobile Mac requires at least 300 seconds of observed user inactivity")
    return {"allowed":not reasons, "reasons":reasons}
def local_policy():
    if platform.system() != "Darwin":
        return {"role":"unassigned", "power":"not_observed", "idle_seconds":None,
                "allowed":True, "reasons":[], "background_mobile_guard_applicable":False}
    power = parse_power(read(["/usr/bin/pmset", "-g", "batt"]))
    idle = parse_idle(read(["/usr/sbin/ioreg", "-r", "-c", "IOHIDSystem"]))
    return {"role":"mac_mobile", "power":power, "idle_seconds":idle,
            "background_mobile_guard_applicable":True, **mobile_admission(power,idle)}
def model_install_admission(free_bytes, policy):
    if not policy.get("background_mobile_guard_applicable"):
        return {"allowed":True,"reasons":[],"min_free_gib":None}
    reasons=list(policy.get("reasons",[]))
    if type(free_bytes) is not int or free_bytes < MAC_MODEL_RESERVE_GIB*1024**3:
        reasons.append("New Mac model weights require 50 GiB free; prefer dedicated storage")
    return {"allowed":not reasons,"reasons":reasons,"min_free_gib":MAC_MODEL_RESERVE_GIB}

def apply_mobile_gate(host, policy):
    """Add restrictions only; never promote an existing blocked gate."""
    host["mobile_policy"] = policy
    host["model_install_policy"] = model_install_admission(host.get("free_bytes"), policy)
    if policy["background_mobile_guard_applicable"] and not policy["allowed"]:
        gate = host["gate"]
        gate["heavy_builds"] = "blocked"
        gate["reasons"] = list(dict.fromkeys(gate["reasons"] + policy["reasons"]))
        if "compilation_gate" in host:
            comp = host["compilation_gate"]
            comp["status"] = "blocked"
            comp["max_jobs"] = 0
            comp["reasons"] = list(dict.fromkeys(comp["reasons"] + policy["reasons"]))
    return host
def placement(workload, nodes, capability=None, model=None, allow_mobile_fallback=False, now=None):
    """Rank explicitly supplied observations, never enroll, dispatch or download."""
    if workload not in WORKLOADS or not isinstance(nodes,list) or len(nodes)>100:
        raise ValueError("Invalid workload or node inventory")
    if any(not isinstance(n,dict) or not isinstance(n.get("id"),str) or
           not re.fullmatch(r"[a-z][a-z0-9-]{0,47}",n["id"]) for n in nodes):
        raise ValueError("Invalid node identifier")
    if len({n["id"] for n in nodes}) != len(nodes):
        raise ValueError("Duplicate node identifiers")
    now = time.time() if now is None else now
    preferred = WORKLOADS[workload]
    eligible=[]; rejected={}
    for n in nodes:
        role=n.get("role"); reasons=[]
        if role not in preferred or ROLES.get(role)!=n.get("platform"):
            reasons.append("Role/platform unsuitable for workload")
        if not all(n.get(k) is True for k in ("authorized","online","resource_ok")):
            reasons.append("Authorization, online state or resource admission missing")
        stamp=n.get("observed_at")
        if type(stamp) not in (int,float) or not math.isfinite(stamp) or not 0 <= now-stamp <= MAX_AGE_SECONDS:
            reasons.append("Missing, future or stale observation")
        caps=n.get("capabilities")
        if not isinstance(caps,list) or workload not in caps or (capability and capability not in caps):
            reasons.append("Required capability not observed")
        if model and (not isinstance(n.get("models"),list) or model not in n["models"]):
            reasons.append("Requested model not present; no automatic download")
        if role=="mac_mobile":
            if workload!="apple" and not allow_mobile_fallback:
                reasons.append("Mac fallback requires explicit opt-in")
            reasons.extend(mobile_admission(n.get("power"), n.get("idle_seconds"))["reasons"])
            disk=n.get("free_gib")
            if type(disk) not in (int,float) or not math.isfinite(disk) or disk<25:
                reasons.append("Mac disk reserve missing or below 25 GiB")
        if reasons:
            rejected[n["id"]]=reasons
        else:
            eligible.append((preferred.index(role),n["id"]))
    eligible.sort()
    return {"status":"candidate" if eligible else "deferred",
            "selected":eligible[0][1] if eligible else None,
            "candidates":[x[1] for x in eligible],"rejected":rejected,
            "advisory_only":True,"network_dispatch":False}
