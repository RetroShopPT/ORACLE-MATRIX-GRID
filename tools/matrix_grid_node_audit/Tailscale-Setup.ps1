# Dot-source only from the local application. No network activity on import.
function Get-GridTailscale {
    $paths = @()
    foreach ($root in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:ProgramW6432)) {
        if ($root) { $paths += (Join-Path $root 'Tailscale\tailscale.exe') }
    }
    $cli = $paths | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    $svc = Get-Service -Name 'Tailscale' -ErrorAction SilentlyContinue
    $state = if ($svc -and $svc.Status -eq 'Running') {'service_running'} elseif ($svc) {'service_stopped'} elseif ($cli) {'detected'} else {'not_detected'}
    [pscustomobject]@{ Installed = [bool]($cli -or $svc); Cli = $cli; State = $state }
}
function Get-GridTailscaleStatus {
    $info = Get-GridTailscale
    if (-not $info.Cli) { return $info.State }
    $p = New-Object System.Diagnostics.Process
    try {
        $p.StartInfo.FileName = $info.Cli
        $p.StartInfo.Arguments = 'status --json'
        $p.StartInfo.UseShellExecute = $false
        $p.StartInfo.CreateNoWindow = $true
        $p.StartInfo.RedirectStandardOutput = $true
        $p.StartInfo.RedirectStandardError = $true
        [void]$p.Start()
        $out = $p.StandardOutput.ReadToEndAsync()
        $err = $p.StandardError.ReadToEndAsync()
        if (-not $p.WaitForExit(8000)) { $p.Kill(); return 'status_timeout' }
        if (-not $out.Wait(1000)) { return 'status_unknown' }
        try {
            $s = $out.Result | ConvertFrom-Json
            $prop = $s.PSObject.Properties['BackendState']
            if ($prop -and $prop.Value -in @('Running','Stopped','NeedsLogin','NeedsMachineAuth','Starting','NoState')) { return [string]$prop.Value }
        } catch { }
        return $info.State
    } catch { return 'status_unknown' } finally { $p.Dispose() }
}
function Install-GridTailscale {
    # Never install over an existing service or client, irrespective of login state.
    if ((Get-GridTailscale).Installed) { return 'already_installed' }
    $version = [version](Get-CimInstance -ClassName Win32_OperatingSystem -OperationTimeoutSec 8 -ErrorAction Stop).Version
    if ($version.Major -lt 10) { throw 'Windows 10 / Server 2016 ou posterior necessario.' }
    $dir = Join-Path ([IO.Path]::GetTempPath()) ('ORACLE-Tailscale-' + [guid]::NewGuid().ToString('N'))
    [void](New-Item -ItemType Directory -Path $dir)
    $file = Join-Path $dir 'tailscale-setup-full-1.106.6.exe'
    $oldTls = [Net.ServicePointManager]::SecurityProtocol
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -Uri 'https://pkgs.tailscale.com/stable/tailscale-setup-full-1.106.6.exe' -OutFile $file -TimeoutSec 180 -MaximumRedirection 0
        $sig = Get-AuthenticodeSignature -LiteralPath $file
        if ($sig.Status -ne 'Valid' -or -not $sig.SignerCertificate) { throw 'Assinatura digital invalida. Instalacao cancelada.' }
        $publisher = $sig.SignerCertificate.GetNameInfo([System.Security.Cryptography.X509Certificates.X509NameType]::SimpleName,$false)
        if ($publisher -notmatch '^Tailscale Inc\.?$') { throw 'Editor inesperado. Instalacao cancelada.' }
        if ((Get-GridTailscale).Installed) { return 'already_installed' }
        # The official interactive installer requests UAC if needed. No silent mode,
        # no forced restart, no login flags, no auth keys, no custom firewall rules.
        $process = Start-Process -FilePath $file -Verb RunAs -Wait -PassThru
        if ($process.ExitCode -notin @(0,1641,3010)) { throw "Instalador terminou com codigo $($process.ExitCode)." }
        if ((Get-GridTailscale).Installed) { return 'installed' }
        return 'installer_finished_verify_manually'
    } finally {
        [Net.ServicePointManager]::SecurityProtocol = $oldTls
        # Only the single file and private temporary directory created above.
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue }
        Remove-Item -LiteralPath $dir -ErrorAction SilentlyContinue
    }
}
