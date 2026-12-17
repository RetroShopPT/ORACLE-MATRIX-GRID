# MATRIX GRID Node Audit 1.1.0 | local inventory and optional Tailscale setup; Windows PowerShell 5.1+
[CmdletBinding()]
param([string]$NodeLabel = "Windows-01", [string]$OutputPath, [switch]$NoGui, [switch]$InstallTailscale)
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Tailscale-Setup.ps1')
$script:Problems = New-Object 'System.Collections.Generic.List[string]'
function Note([string]$Code) { $script:Problems.Add($Code) }
function Read-Cim([string]$Class) {
    try { @(Get-CimInstance -ClassName $Class -OperationTimeoutSec 8 -ErrorAction Stop) }
    catch { Note "cim_$Class"; @() }
}
function Prop($Object,[string]$Name) {
    if ($null -ne $Object) {
        $p = $Object.PSObject.Properties[$Name]
        if ($null -ne $p) { return $p.Value }
    }
    return $null
}
function Number($Value) {
    if ($null -eq $Value -or "$Value" -eq '') { return $null }
    try { [long]$Value } catch { $null }
}
function Clean-Text($Value) {
    if ($null -eq $Value) { return $null }
    $s = ([string]$Value -replace '[\x00-\x1F\x7F]', '').Trim()
    if ($s.Length -gt 160) { $s = $s.Substring(0,160) }
    if ($s) { $s } else { $null }
}
function Has-Tool([string]$Name) {
    return [bool](Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue)
}
function Read-Nvidia {
    $paths = @((Join-Path $env:SystemRoot 'System32\nvidia-smi.exe'))
    if ($env:ProgramFiles) { $paths += (Join-Path $env:ProgramFiles 'NVIDIA Corporation\NVSMI\nvidia-smi.exe') }
    $exe = $paths | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (-not $exe) { return @() }
    $p = New-Object System.Diagnostics.Process
    try {
        $p.StartInfo.FileName = $exe
        $p.StartInfo.Arguments = '--query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits'
        $p.StartInfo.UseShellExecute = $false
        $p.StartInfo.CreateNoWindow = $true
        $p.StartInfo.RedirectStandardOutput = $true
        $p.StartInfo.RedirectStandardError = $true
        [void]$p.Start()
        $out = $p.StandardOutput.ReadToEndAsync()
        $err = $p.StandardError.ReadToEndAsync()
        if (-not $p.WaitForExit(8000)) { $p.Kill(); Note 'nvidia_timeout'; return @() }
        if ($p.ExitCode -ne 0) { Note 'nvidia_query_failed'; return @() }
        if (-not $out.Wait(1000)) { Note 'nvidia_output_timeout'; return @() }
        foreach ($line in ($out.Result -split '\r?\n')) {
            if ($line -match '^\s*(.+?),\s*(\d+),\s*([0-9.]+)\s*$') {
                [ordered]@{ model = Clean-Text $Matches[1]; vram_bytes = ([long]$Matches[2] * 1MB); driver = $Matches[3] }
            }
        }
    } catch { Note 'nvidia_unavailable' } finally { $p.Dispose() }
}
function New-Inventory([string]$Label) {
    if ($Label -notmatch '^[A-Za-z][A-Za-z0-9-]{0,47}$') { throw 'Use an alias such as Windows-01 (letters, digits, hyphens only).' }
    $script:Problems.Clear()
    $ts = Get-GridTailscale
    Note ('tailscale_' + $ts.State)
    $os = Read-Cim 'Win32_OperatingSystem' | Select-Object -First 1
    $cpu = @(Read-Cim 'Win32_Processor')
    $computer = Read-Cim 'Win32_ComputerSystem' | Select-Object -First 1
    $physical = $null
    if ($cpu.Count -gt 0 -and @($cpu | Where-Object { $null -eq (Prop $_ 'NumberOfCores') }).Count -eq 0) {
        $physical = [long](($cpu | Measure-Object -Property NumberOfCores -Sum).Sum)
    }
    $logical = Number (Prop $computer 'NumberOfLogicalProcessors')
    if (-not $logical) { $logical = [Environment]::ProcessorCount }
    $total = Number (Prop $computer 'TotalPhysicalMemory')
    $freeKiB = Number (Prop $os 'FreePhysicalMemory')
    $available = if ($null -ne $freeKiB) { $freeKiB * 1KB } else { $null }
    $loads = @($cpu | ForEach-Object { Number (Prop $_ 'LoadPercentage') } | Where-Object { $null -ne $_ })
    $load = if ($loads.Count -gt 0) { [math]::Round(($loads | Measure-Object -Average).Average,1) } else { $null }
    $arch = switch (Number (Prop ($cpu | Select-Object -First 1) 'Architecture')) {
        0 {'x86'} 9 {'x86_64'} 12 {'arm64'} default {'unknown'}
    }
    $volumes = @()
    $i=0
    foreach ($d in @(Read-Cim 'Win32_LogicalDisk' | Where-Object { $_.DriveType -eq 3 })) {
        $i++
        $volumes += [ordered]@{ alias="disk-$i"; total_bytes=Number (Prop $d 'Size'); free_bytes=Number (Prop $d 'FreeSpace') }
    }
    $adapters = @(Read-Cim 'Win32_VideoController' | ForEach-Object {
        [ordered]@{ model=Clean-Text (Prop $_ 'Name'); driver=Clean-Text (Prop $_ 'DriverVersion'); vram_bytes=$null }
    })
    $nv = @(Read-Nvidia)
    $tools = [ordered]@{}
    foreach ($t in @('git','python','cmake','ninja','clang','gcc','cl','dotnet','quartus_sh','verilator','iverilog','ghdl','nvcc','nvidia-smi','docker','wsl')) {
        $tools[$t] = Has-Tool "$t.exe"
    }
    $product = Number (Prop $os 'ProductType')
    $role = if ($product -eq 1) {'workstation'} elseif ($product -in @(2,3)) {'server'} else {'unknown'}
    [ordered]@{
        schema='matrix-grid.node-audit.v1'; collector='windows-powershell-1.0.0'
        node=$Label; observed_at=[DateTime]::UtcNow.ToString('o')
        os=[ordered]@{ family='Windows'; name=Clean-Text (Prop $os 'Caption'); version=Clean-Text (Prop $os 'Version'); build=Clean-Text (Prop $os 'BuildNumber'); role=$role }
        cpu=[ordered]@{ architecture=$arch; models=@($cpu | ForEach-Object { Clean-Text (Prop $_ 'Name') } | Where-Object { $_ } | Select-Object -Unique); logical_cores=$logical; physical_cores=$physical; utilization_percent=$load }
        memory=[ordered]@{ total_bytes=$total; available_bytes=$available }
        storage=$volumes
        gpu=[ordered]@{ adapters=$adapters; nvidia=$nv; note='VRAM only from NVIDIA query; other adapters unknown' }
        tools_on_path=$tools
        observations=@($script:Problems.ToArray())
        execution=[ordered]@{ remote_execution=$false; network_requests=$false; benchmark_performed=$false; enrollment_performed=$false }
    }
}
function Save-Inventory($Report,[string]$Path) {
    if ([IO.Path]::GetExtension($Path) -ne '.json') { throw 'Select a .json output file.' }
    $json=ConvertTo-Json -InputObject $Report -Depth 10
    # CreateNew avoids overwriting an existing report.
    $stream=[IO.File]::Open($Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $writer=[System.IO.StreamWriter]::new($stream,[System.Text.UTF8Encoding]::new($false)); try {$writer.WriteLine($json)} finally {$writer.Dispose()} }
    finally {$stream.Dispose()}
}
if ($InstallTailscale -and -not $NoGui) { throw 'Use -NoGui -InstallTailscale for command-line installation.' }
if ($NoGui) {
    $report=New-Inventory $NodeLabel
    if (-not $OutputPath) { $OutputPath=Join-Path (Get-Location) ("matrix-grid-{0}-{1}.json" -f $NodeLabel,[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')) }
    Save-Inventory $report $OutputPath
    Write-Output "Report saved: $OutputPath"
    Write-Output ("Tailscale: " + (Get-GridTailscaleStatus))
    if ($InstallTailscale) {
        if ((Get-GridTailscale).Installed) { Write-Output 'Tailscale ja instalado; nenhuma alteracao.' }
        elseif ((Read-Host 'Instalar Tailscale oficial (SIM para confirmar)?') -ceq 'SIM') { Write-Output (Install-GridTailscale) }
    }
    Write-Output 'Para entrar na rede, use Log in na app oficial. Nao partilhe chaves.' 
    exit 0
}
try { Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing }
catch { Write-Error 'GUI unavailable. Run with -NoGui -NodeLabel Windows-01 from PowerShell.'; exit 1 }
[System.Windows.Forms.Application]::EnableVisualStyles()
$form=New-Object System.Windows.Forms.Form
$form.Text='ORACLE | MATRIX GRID - Node Audit'
$form.Size=New-Object System.Drawing.Size(760,650)
$form.MinimumSize=New-Object System.Drawing.Size(760,650)
$form.StartPosition='CenterScreen'
$form.BackColor=[System.Drawing.Color]::FromArgb(20,25,35)
$form.ForeColor=[System.Drawing.Color]::WhiteSmoke
$form.Font=New-Object System.Drawing.Font('Segoe UI',10)
function Add-Label([string]$Text,[int]$X,[int]$Y,[int]$W,[int]$H) {
    $l=New-Object System.Windows.Forms.Label; $l.Text=$Text; $l.Location=New-Object System.Drawing.Point($X,$Y); $l.Size=New-Object System.Drawing.Size($W,$H); $form.Controls.Add($l); $l
}
$title=Add-Label 'MATRIX GRID | Node Audit' 24 20 640 42
$title.Font=New-Object System.Drawing.Font('Segoe UI',22,[System.Drawing.FontStyle]::Bold)
$null=Add-Label 'Auditoria local + instalacao opcional do Tailscale oficial.' 27 68 635 35
$null=Add-Label 'Nome do no (alias)' 27 112 185 25
$alias=New-Object System.Windows.Forms.TextBox; $alias.Text=$NodeLabel; $alias.Location=New-Object System.Drawing.Point(220,109); $alias.Width=290; $form.Controls.Add($alias)
$run=New-Object System.Windows.Forms.Button; $run.Text='Auditar maquina'; $run.Location=New-Object System.Drawing.Point(27,154); $run.Size=New-Object System.Drawing.Size(205,42); $run.BackColor=[System.Drawing.Color]::FromArgb(50,101,189); $run.ForeColor=[System.Drawing.Color]::White; $run.FlatStyle='Flat'; $form.Controls.Add($run)
$save=New-Object System.Windows.Forms.Button; $save.Text='Guardar relatorio JSON'; $save.Location=New-Object System.Drawing.Point(245,154); $save.Size=New-Object System.Drawing.Size(235,42); $save.Enabled=$false; $form.Controls.Add($save)
$netStatus=Add-Label ('Tailscale: ' + (Get-GridTailscale).State) 27 210 690 25
$install=New-Object System.Windows.Forms.Button; $install.Text='Instalar Tailscale'; $install.Location=New-Object System.Drawing.Point(27,245); $install.Size=New-Object System.Drawing.Size(205,42); $install.Enabled=-not (Get-GridTailscale).Installed; $form.Controls.Add($install)
$check=New-Object System.Windows.Forms.Button; $check.Text='Verificar Tailscale'; $check.Location=New-Object System.Drawing.Point(245,245); $check.Size=New-Object System.Drawing.Size(235,42); $form.Controls.Add($check)
$null=Add-Label 'Apos instalar: Log in no Tailscale com a conta da rede autorizada.' 27 298 685 27
$status=Add-Label 'Pronto a iniciar.' 27 330 700 30
$preview=New-Object System.Windows.Forms.TextBox; $preview.Multiline=$true; $preview.ReadOnly=$true; $preview.ScrollBars='Both'; $preview.WordWrap=$false; $preview.Location=New-Object System.Drawing.Point(27,365); $preview.Size=New-Object System.Drawing.Size(690,225); $preview.Anchor='Top,Bottom,Left,Right'; $preview.BackColor=[System.Drawing.Color]::FromArgb(30,37,49); $preview.ForeColor=[System.Drawing.Color]::WhiteSmoke; $preview.Font=New-Object System.Drawing.Font('Consolas',10); $form.Controls.Add($preview)
$script:Report=$null
$check.Add_Click({
    $netStatus.Text='A verificar estado local...'; $form.Refresh()
    $netStatus.Text='Tailscale: ' + (Get-GridTailscaleStatus)
    $install.Enabled=-not (Get-GridTailscale).Installed
})
$install.Add_Click({
    if ((Get-GridTailscale).Installed) { $install.Enabled=$false; $netStatus.Text='Tailscale ja instalado. Conta preservada.'; return }
    $consent=[System.Windows.Forms.MessageBox]::Show('Descarregar o instalador oficial e assinado do Tailscale? Pode pedir permissao de administrador. Nao modifica contas existentes. Instale apenas num servidor autorizado.','Instalar Tailscale','YesNo','Question')
    if ($consent -ne [System.Windows.Forms.DialogResult]::Yes) { return }
    $install.Enabled=$false; $run.Enabled=$false; $check.Enabled=$false
    $netStatus.Text='A descarregar e verificar assinatura; aguarde...'; $form.Refresh()
    try { $netStatus.Text='Tailscale: ' + (Install-GridTailscale) }
    catch { $netStatus.Text='Instalacao nao concluida. ' + $_.Exception.Message }
    finally { $install.Enabled=-not (Get-GridTailscale).Installed; $run.Enabled=$true; $check.Enabled=$true }
})

$run.Add_Click({
    $run.Enabled=$false; $save.Enabled=$false; $status.Text='A recolher inventario local...'; $preview.Clear(); $alias.Enabled=$false; $form.Refresh()
    try {
        $script:Report=New-Inventory $alias.Text
        $preview.Text=ConvertTo-Json -InputObject $script:Report -Depth 10
        $status.Text='Auditoria concluida. Revê o relatorio antes de o partilhar.'
        $save.Enabled=$true
    } catch { $status.Text='Falha na auditoria ou alias invalido. Tenta novamente.' }
    finally { $run.Enabled=$true; $alias.Enabled=$true }
})
$save.Add_Click({
    $dialog=New-Object System.Windows.Forms.SaveFileDialog
    $dialog.Filter='JSON (*.json)|*.json'; $dialog.FileName=("matrix-grid-{0}-{1}.json" -f $script:Report.node,[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss'))
    try { if ($dialog.ShowDialog() -eq 'OK') { Save-Inventory $script:Report $dialog.FileName; $status.Text='Relatorio guardado. Envia apenas o ficheiro JSON.' } }
    catch {$status.Text='Nao foi possivel guardar. Escolhe um nome novo e pasta gravavel.'}
    finally {$dialog.Dispose()}
})
[void]$form.ShowDialog()
$form.Dispose()
