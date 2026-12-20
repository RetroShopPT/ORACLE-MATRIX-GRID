$ErrorActionPreference='Stop'
$job='MATRIX-GRID-Oracle13'
$dir=$PSScriptRoot
$py=(Resolve-Path "$dir/../../venv/Scripts/pythonw.exe").Path
$u=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$a=New-ScheduledTaskAction -Execute $py -Argument '-B grid13.py' -WorkingDirectory $dir
$t=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(15) -RepetitionInterval (New-TimeSpan -Minutes 15)
Register-ScheduledTask -TaskName $job -Action $a -Trigger $t -Principal (New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Limited) -Settings (New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -MultipleInstances IgnoreNew -StartWhenAvailable)
Start-ScheduledTask $job