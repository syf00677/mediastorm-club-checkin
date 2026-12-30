@echo off
chcp 65001 >nul
title S Movies 2.4.4 lite
set "SM_SELF=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=Get-Content -LiteralPath $env:SM_SELF -Raw; $i=$t.IndexOf('#SM244'); Invoke-Expression $t.Substring($i+6)"
if errorlevel 1 (
  echo.
  echo Setup did not finish. Read the message above, then try again.
  pause
)
exit /b %errorlevel%
#SM244
$ErrorActionPreference = 'Stop'
$zipHash = '1dd279cf8f4218ccee76cf4867a202ed1138bb0c0994b3883e7f20549b793e2b'
$here = Split-Path -Parent $env:SM_SELF
$runtimePage = 'https://aka.ms/dotnet/8.0/windowsdesktop-runtime-win-x64.exe'

function HasDesktopRuntime8 {
    $reg = 'HKLM:\SOFTWARE\dotnet\Setup\InstalledVersions\x64\sharedfx\Microsoft.WindowsDesktop.App'
    try {
        $props = (Get-ItemProperty -LiteralPath $reg -ErrorAction Stop).PSObject.Properties.Name
        if ($props | Where-Object { $_ -like '8.*' }) { return $true }
    } catch { }
    $cmd = Get-Command dotnet -ErrorAction SilentlyContinue
    if ($cmd) {
        $listed = & dotnet --list-runtimes 2>$null
        if ($listed -match 'Microsoft\.WindowsDesktop\.App 8\.') { return $true }
    }
    return $false
}

if (-not (HasDesktopRuntime8)) {
    $msg = "S Movies lite needs the .NET 8 Desktop Runtime (x64), which is not installed yet.`r`n`r`n" +
           "Download address (copied to your clipboard):`r`n$runtimePage`r`n`r`n" +
           "Install it, then double-click this file again. " +
           "The full S-Movies-2.4.4 zip needs no .NET runtime and already includes libmpv."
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
    'https://gcore.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/s-movies-2.4.4-lite'
)
$b64File = Join-Path $env:TEMP 'S-Movies-2.4.4-lite.zip.b64.txt'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$got = $false
foreach ($base in $bases) {
    try {
        Write-Host "Trying $base"
        Invoke-WebRequest -Uri "$base/S-Movies-2.4.4-lite.zip.b64.txt" -OutFile $b64File -UseBasicParsing -TimeoutSec 300
        if ((Get-Item -LiteralPath $b64File).Length -gt 100000) { $got = $true; break }
    } catch {
        Write-Host "  mirror failed: $($_.Exception.Message)"
    }
}
if (-not $got) { throw 'All mirrors failed. Check the network and double-click again.' }

$zipFile = Join-Path $here 'S-Movies-2.4.4-lite.zip'
$clean = (Get-Content -LiteralPath $b64File -Raw) -replace '\s', ''
[IO.File]::WriteAllBytes($zipFile, [Convert]::FromBase64String($clean))
$actual = (Get-FileHash -LiteralPath $zipFile -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $zipHash) {
    throw "SHA-256 mismatch (got $actual). Delete S-Movies-2.4.4-lite.zip and retry."
}
Expand-Archive -LiteralPath $zipFile -DestinationPath $here -Force
Write-Host "Verified and extracted to $here. Starting S Movies..."
Write-Host 'First built-in playback will offer to download the libmpv component (about 32 MB).'
Start-Process -FilePath (Join-Path $here 'S Movies.exe')
