$ErrorActionPreference='Stop'
$u=[Security.Principal.WindowsIdentity]::GetCurrent()
if($u.Name -ne "$env:COMPUTERNAME\Oracle"){throw 'Run as the original Oracle account'}
$p=New-ScheduledTaskPrincipal -UserId $u.Name -LogonType S4U -RunLevel Limited
foreach($name in 'ORACLE-OLIE-v53-Code','ORACLE-OLIE-v50-CCR','ORACLE-XLD-Continuous-Specialist'){
 $t=Get-ScheduledTask -TaskName $name -TaskPath '\'
 if($t.Principal.LogonType -eq 'S4U'){continue}
 if($t.Principal.LogonType -ne 'Interactive' -or $t.Principal.UserId -notin @('Oracle',$u.Name,$u.User.Value)){throw 'Unexpected principal'}
 $backup=Join-Path $PSScriptRoot "$name.original.xml"
 if(!(Test-Path $backup)){Export-ScheduledTask -TaskName $name | Set-Content -Encoding Unicode $backup}
 $settings=$t.Settings
 $settings.StartWhenAvailable=$true
 Set-ScheduledTask -TaskName $name -TaskPath '\' -Principal $p -Settings $settings
 if((Get-ScheduledTask -TaskName $name -TaskPath '\').Principal.LogonType -ne 'S4U'){throw 'Verification failed'}
}
