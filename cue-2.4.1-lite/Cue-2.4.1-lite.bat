@echo off
chcp 65001 >nul
rem Cue 2.4.1 lite single-file installer: double-click this one .bat.
rem It downloads the lite zip from a domestic mirror, verifies SHA-256,
rem extracts Cue.exe next to this file and starts it. No .ps1 needed.
set "CUE_BAT=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "iex (((Get-Content -LiteralPath $env:CUE_BAT -Raw) -split '#PSSTART')[-1])"
if errorlevel 1 (
  echo.
  echo Cue lite setup did not finish. Read the message above.
  pause
)
exit /b %errorlevel%
#PSSTART
$ErrorActionPreference = 'Stop'
$zipHash = 'bb835547ced69485083a5d9028a4ca839de91327afbe919fc392fbef78e8e597'
$runtimeUrl = 'https://aka.ms/dotnet/8.0/windowsdesktop-runtime-win-x64.exe'
$here = Split-Path -Parent $env:CUE_BAT
function Test-DesktopRuntime8 {
    $reg = 'HKLM:\SOFTWARE\dotnet\Setup\InstalledVersions\x64\sharedfx\Microsoft.WindowsDesktop.App'
    try {
        $versions = (Get-ItemProperty $reg -ErrorAction Stop).PSObject.Properties.Name
        if ($versions | Where-Object { $_ -like '8.*' }) { return $true }
    } catch { }
    $dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
    if ($dotnet) {
        $listed = & dotnet --list-runtimes 2>$null
        if ($listed -match 'Microsoft\.WindowsDesktop\.App 8\.') { return $true }
    }
    return $false
}
if (-not (Test-DesktopRuntime8)) {
    $msg = "This PC is missing the .NET 8 Desktop Runtime (x64), so Cue lite would not open.`r`n`r`n" +
           "Download and install it first (the address is copied to your clipboard):`r`n$runtimeUrl`r`n`r`n" +
           "Then double-click this file again. Or use the full Cue-2.4.1 zip, which needs no runtime."
    Write-Host $msg
    try { Set-Clipboard -Value $runtimeUrl } catch { }
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show($msg, 'Cue lite: runtime missing') | Out-Null
    } catch { }
    exit 1
}
Write-Host '.NET 8 Desktop Runtime found. Downloading Cue 2.4.1 lite...'
$mirrors = @(
    'https://cdn.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.4.1-lite',
    'https://fastly.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.4.1-lite',
    'https://gcore.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.4.1-lite',
    'https://gh-proxy.com/https://raw.githubusercontent.com/syf00677/mediastorm-club-checkin/master/cue-2.4.1-lite'
)
$tmp = Join-Path $env:TEMP 'Cue-2.4.1-lite.zip.b64.txt'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$fetched = $false
foreach ($base in $mirrors) {
    try {
        Write-Host "Trying $base"
        Invoke-WebRequest -Uri "$base/Cue-2.4.1-lite.zip.b64.txt" -OutFile $tmp -UseBasicParsing -TimeoutSec 300
        if ((Get-Item $tmp).Length -gt 100000) { $fetched = $true; break }
    } catch { Write-Host "  mirror failed: $($_.Exception.Message)" }
}
if (-not $fetched) { throw 'All mirrors failed. Check the network and double-click again.' }
$zipPath = Join-Path $here 'Cue-2.4.1-lite.zip'
$clean = (Get-Content $tmp -Raw) -replace '\s', ''
[IO.File]::WriteAllBytes($zipPath, [Convert]::FromBase64String($clean))
$actual = (Get-FileHash $zipPath -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $zipHash) { throw "SHA-256 mismatch (got $actual). Delete Cue-2.4.1-lite.zip and retry." }
Expand-Archive -Path $zipPath -DestinationPath $here -Force
Write-Host "Done: Cue.exe extracted to $here (SHA-256 verified). Starting Cue..."
Start-Process (Join-Path $here 'Cue.exe')
