$ErrorActionPreference='Stop'
$base=(Get-Location).Path
$py="$base\..\..\venv\Scripts\python.exe"
if (!(Test-Path olie50.json)) {throw 'Run olie50.py first'}
@'
from pathlib import Path
p=Path('bridge.py')
s=p.read_bytes()
needle=b'    computed=exact(question)'
assert s.count(needle)==1 and b'olie50' not in s
with open('bridge.pre50','xb') as f:
    f.write(s)
new=s.replace(needle,b'    from .olie50 import lookup\n    computed=lookup(question) or exact(question)')
compile(new,str(p),'exec')
Path('bridge.tmp').write_bytes(new)
Path('bridge.tmp').replace(p)
'@ | & $py -
if ($LASTEXITCODE) {throw 'Bridge patch failed'}
$a=New-ScheduledTaskAction -Execute (Resolve-Path $py).Path -Argument '-B olie50.py' -WorkingDirectory $base
$t=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(30) -RepetitionInterval (New-TimeSpan -Minutes 30)
$p=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$s=New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -MultipleInstances IgnoreNew
$name='ORACLE-OLIE-v50-CCR'
Register-ScheduledTask -TaskName $name -Action $a -Trigger $t -Principal $p -Settings $s
Start-ScheduledTask -TaskName $name
