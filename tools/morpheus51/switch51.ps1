$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$job='Morpheus-CPU5'
if((Get-ScheduledTask $job).Actions.Arguments -ne '-B serve5.py'){throw 'unexpected launcher'}
if(Test-Path serve5.before51){throw 'already migrated'}
$owner=(Get-NetTCPConnection -LocalPort 11440 -State Listen).OwningProcess
$p=Get-CimInstance Win32_Process -Filter "ProcessId=$owner"
if($p.Name -ne 'ollama.exe' -or (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)").CommandLine -notmatch 'serve5\.py'){throw 'unexpected owner'}
if(Get-NetTCPConnection -LocalPort 11440 -State Established -ErrorAction SilentlyContinue){throw 'busy'}
if(!(Test-Path "$env:LOCALAPPDATA/Oracle/Morpheus51/manifests/registry.ollama.ai/library/gemma3/4b")){throw 'cache not ready'}
Copy-Item serve5.py serve5.before51
Copy-Item resident51.py serve5.py -Force
Stop-Process -Id $owner
Start-Sleep 3
Start-ScheduledTask $job
Start-Sleep 4
(Invoke-RestMethod http://127.0.0.1:11440/api/tags).models.name
& ../venv/Scripts/python.exe -B -u gemtest5.py