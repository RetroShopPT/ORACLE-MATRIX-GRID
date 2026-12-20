$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
$python=(Resolve-Path "$dir/../venv/Scripts/python.exe").Path
$job='ORACLE-OLIE-Functions-v43'
$action=New-ScheduledTaskAction -Execute $python -Argument '-B functions43.py' -WorkingDirectory $dir
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(23) -RepetitionInterval (New-TimeSpan -Minutes 23)
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 4) -StartWhenAvailable
$principal=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $job -Action $action -Trigger $trigger -Settings $settings -Principal $principal
Start-ScheduledTask -TaskName $job
