$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
$python=(Resolve-Path "$dir/../venv/Scripts/python.exe").Path
$job='ORACLE-OLIE-Checks-v46'
$action=New-ScheduledTaskAction -Execute $python -Argument '-B jobs46.py' -WorkingDirectory $dir
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddHours(1) -RepetitionInterval (New-TimeSpan -Hours 1)
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -StartWhenAvailable
$principal=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $job -Action $action -Trigger $trigger -Settings $settings -Principal $principal
Start-ScheduledTask -TaskName $job
