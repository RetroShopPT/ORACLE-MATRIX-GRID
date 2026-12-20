$ErrorActionPreference='Stop'
$job='Morpheus-CPU51'
$a=New-ScheduledTaskAction -Execute (Resolve-Path venv/Scripts/pythonw.exe).Path -Argument '-B serve51.py' -WorkingDirectory (Resolve-Path research-v4).Path
$u=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
Register-ScheduledTask -TaskName $job -Action $a -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $u) -Principal (New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Limited) -Settings (New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([timespan]::Zero) -MultipleInstances IgnoreNew)
Start-ScheduledTask $job
