@echo off
chcp 65001 >nul
title S Movies 2.4.4 lite fixed
set "SM_SELF=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText($env:SM_SELF); $m='#SM'+'244R'; $j=$t.IndexOf($m); if($j -lt 0){exit 2}; $k=$t.IndexOf([char]10,$j); if($k -lt 0){exit 2}; $s=$t.Substring($k+1); $p=Join-Path $env:TEMP 'S-Movies-244-setup.ps1'; [IO.File]::WriteAllText($p,$s); & $p"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo Setup did not finish. Read the message above, then try again.
  pause
)
exit /b %RC%
#SM244R
$ErrorActionPreference = 'Stop'
$zipHash = 'b79462218d5a7cecd1c20886e8fecdacf06be78e696eb3fb96cd821ace45a34f'
$here = Split-Path -Parent $env:SM_SELF
$runtimePage = 'https://aka.ms/dotnet/8.0/windowsdesktop-runtime-win-x64.exe'

function HasDesktopRuntime8 {
    $reg = 'HKLM:\SOFTWARE\dotnet\Setup\InstalledVersions\x64\sharedfx\Microsoft.WindowsDesktop.App'
    try {
        $props = (Get-ItemProperty -LiteralPath $reg -ErrorAction Stop).PSObject.Properties.Name
        foreach ($name in @($props)) {
            if ($name -like '8.*') { return $true }
        }
    } catch { }
    $cmd = Get-Command dotnet -ErrorAction SilentlyContinue
    if ($cmd) {
        $listed = @(& dotnet --list-runtimes 2>$null)
        foreach ($line in $listed) {
            if ($line -match 'Microsoft\.WindowsDesktop\.App 8\.') { return $true }
        }
    }
    return $false
}

if (-not (HasDesktopRuntime8)) {
    $msg = 'S Movies lite needs the .NET 8 Desktop Runtime (x64), which is not installed yet.' + [Environment]::NewLine + [Environment]::NewLine + 'Download address (copied to your clipboard):' + [Environment]::NewLine + $runtimePage + [Environment]::NewLine + [Environment]::NewLine + 'Install it, then double-click this file again.'
    Write-Host $msg
    try { Set-Clipboard -Value $runtimePage } catch { }
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show($msg, 'S Movies lite') | Out-Null
    } catch { }
    exit 1
}

Write-Host 'Downloading S Movies 2.4.4 lite from a domestic mirror...'
$bases = @(
    'https://gh-proxy.com/https://raw.githubusercontent.com/syf00677/mediastorm-club-checkin/master/s-movies-2.4.4-lite',
    'https://cdn.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/s-movies-2.4.4-lite',
    'https://fastly.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/s-movies-2.4.4-lite',
    'https://gcore.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/s-movies-2.4.4-lite',
    'https://raw.githubusercontent.com/syf00677/mediastorm-club-checkin/master/s-movies-2.4.4-lite'
)
$b64File = Join-Path $env:TEMP 'S-Movies-2.4.4-lite.zip.b64.txt'
$zipFile = Join-Path $env:TEMP 'S-Movies-2.4.4-lite.zip'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$got = $false
foreach ($base in $bases) {
    try {
        Write-Host ('Trying ' + $base)
        Invoke-WebRequest -Uri ($base + '/S-Movies-2.4.4-lite.zip.b64.txt') -OutFile $b64File -UseBasicParsing -TimeoutSec 300
        if ((Get-Item -LiteralPath $b64File).Length -gt 100000) { $got = $true; break }
    } catch {
        Write-Host ('Failed: ' + $_.Exception.Message)
    }
}
if (-not $got) {
    Write-Host 'Download failed from all mirrors. Check your network and try again.'
    exit 1
}

Write-Host 'Decoding and verifying...'
$b64 = [IO.File]::ReadAllText($b64File) -replace '\s', ''
$bytes = [Convert]::FromBase64String($b64)
[IO.File]::WriteAllBytes($zipFile, $bytes)
$actual = (Get-FileHash -LiteralPath $zipFile -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $zipHash) {
    Write-Host ('SHA-256 mismatch. Expected ' + $zipHash + ' but got ' + $actual)
    Write-Host 'The download was incomplete or corrupted. Please try again.'
    exit 1
}

Write-Host ('Installing to ' + $here + ' ...')
Expand-Archive -LiteralPath $zipFile -DestinationPath $here -Force
$exe = Join-Path $here 'S Movies.exe'
if (-not (Test-Path -LiteralPath $exe)) {
    Write-Host 'Install finished but S Movies.exe was not found.'
    exit 1
}
Write-Host 'Done. Starting S Movies...'
Start-Process -FilePath $exe -WorkingDirectory $here
exit 0
