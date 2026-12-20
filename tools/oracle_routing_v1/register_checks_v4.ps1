$ErrorActionPreference='Stop'
$name='ORACLE-Local-Checks-v4'
$root=(Get-Location).Path
$python='E:\ORACLE-MATRIX-GRID\venv\Scripts\pythonw.exe'
if (!(Test-Path $python) -or !(Test-Path "$root\local_checks_v4.py")) {throw 'Runtime not found'}
$action=New-ScheduledTaskAction -Execute $python -Argument ('-B "'+$root+'\local_checks_v4.py" tick') -WorkingDirectory $root
$user=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$hour=New-ScheduledTaskTrigger -Once -At (Get-Date).AddHours(1) -RepetitionInterval (New-TimeSpan -Hours 1)
$login=New-ScheduledTaskTrigger -AtLogOn -User $user
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -StartWhenAvailable
Register-ScheduledTask -TaskName $name -Action $action -Trigger @($hour,$login) -Principal $principal -Settings $settings
Start-ScheduledTask -TaskName $name