"""Battery policy scoped to bounded MATRIX GRID work."""
import re,subprocess
from pathlib import Path
FLAG=Path(__file__).with_name('.low-battery13')
def allow(raw,paused):
    if "Now drawing from 'AC Power'" in raw:return True
    if "Now drawing from 'Battery Power'" not in raw:return False
    m=re.search(r'(\d+)%',raw)
    return bool(m and (20 if paused else 16)<=int(m[1])<=100)
def power_policy(portable=True):
    power=subprocess.check_output(['/usr/bin/pmset','-g','batt'],text=True,timeout=2)
    if not allow(power,FLAG.exists()):
        FLAG.touch()
        return 'mobile_deferred'
    FLAG.unlink(missing_ok=True)
    if portable and "Now drawing from 'Battery Power'" in power:return 'windows_preferred'
    return 'ready'
def admission(gate):
    # Replace the AC and keyboard-idle requirements only for fixed GRID jobs.
    from resource_policy import mobile_admission
    replaced=set(mobile_admission('battery',0)['reasons'])
    if any(s not in replaced for s in gate['reasons']) or (not gate['allowed'] and not gate['reasons']):return 'resource_deferred'
    thermal=subprocess.check_output(['/usr/bin/pmset','-g','therm'],text=True,timeout=2)
    if re.search(r'(?:Thermal_Level|Performance_Level)\s*=\s*[1-9]|CPU_Speed_Limit\s*=\s*\d{1,2}\b',thermal):return 'resource_deferred'
    return 'ready'
