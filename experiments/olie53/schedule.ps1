$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$a=New-ScheduledTaskAction -Execute "$root\venv\Scripts\python.exe" -Argument '-B worker.py' -WorkingDirectory $PSScriptRoot
$t=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(30) -RepetitionInterval (New-TimeSpan -Hours 1)
$s=New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 12) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'ORACLE-OLIE-v53-Code' -Action $a -Trigger $t -Settings $s -RunLevel Limited
