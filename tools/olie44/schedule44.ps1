$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
$python=(Resolve-Path "$dir/../venv/Scripts/python.exe").Path
$job='ORACLE-OLIE-Memory-v44'
$action=New-ScheduledTaskAction -Execute $python -Argument '-B sync44.py' -WorkingDirectory $dir
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(15) -RepetitionInterval (New-TimeSpan -Minutes 15)
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 3) -StartWhenAvailable
$principal=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $job -Action $action -Trigger $trigger -Settings $settings -Principal $principal
Start-ScheduledTask -TaskName $job
