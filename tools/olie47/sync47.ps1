$ErrorActionPreference='Stop'
$job='ORACLE-OLIE-Memory-v44'
$dir=$PSScriptRoot
$python=(Resolve-Path "$dir/../venv/Scripts/python.exe").Path
$old=Get-ScheduledTask -TaskName $job
if($old.Actions.Arguments -notmatch 'sync44.py'){throw 'unexpected revision'}
Export-ScheduledTask -TaskName $job|Out-File -NoClobber "$dir/lab47/sync-before47.xml"
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(3) -RepetitionInterval (New-TimeSpan -Minutes 3)
$action=New-ScheduledTaskAction -Execute $python -Argument '-B sync47.py' -WorkingDirectory $dir
Set-ScheduledTask -TaskName $job -Action $action -Trigger $trigger|Out-Null
Start-ScheduledTask -TaskName $job
