$ErrorActionPreference='Stop'
$principal=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType S4U -RunLevel Limited
foreach ($name in 'ORACLE-XLD-Continuous-Specialist','ORACLE-OLIE-v50-CCR'){
  $task=Get-ScheduledTask -TaskName $name
  if ($task.Principal.LogonType -eq 'Interactive'){
    Export-ScheduledTask -TaskName $name | Set-Content -Encoding Unicode -Path "$name.pre51.xml"
    Set-ScheduledTask -TaskName $name -Principal $principal
  }
  (Get-ScheduledTask -TaskName $name).Principal.LogonType
}
