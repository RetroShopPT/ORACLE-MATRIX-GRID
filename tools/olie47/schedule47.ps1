$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
$python=(Resolve-Path "$dir/../venv/Scripts/python.exe").Path
$principal=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
foreach($name in 'Teachers','Maintenance'){
 $job="ORACLE-OLIE-$name-v47"
 $minutes=if($name -eq 'Teachers'){23}else{60}
 $action=New-ScheduledTaskAction -Execute $python -Argument ("-B "+$name.ToLower()+"47.py") -WorkingDirectory $dir
 $trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes($minutes) -RepetitionInterval (New-TimeSpan -Minutes $minutes)
 $settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -StartWhenAvailable
 Register-ScheduledTask -TaskName $job -Action $action -Trigger $trigger -Settings $settings -Principal $principal
 Start-ScheduledTask -TaskName $job
}