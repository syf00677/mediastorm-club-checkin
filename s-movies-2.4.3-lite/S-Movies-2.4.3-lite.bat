@echo off
chcp 65001 >nul
title S Movies 2.4.3 lite
set "SM_BAT=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$raw=Get-Content -LiteralPath $env:SM_BAT -Raw; $parts=$raw -split '#SM_PS_BEGIN'; Invoke-Expression $parts[$parts.Count-1]"
if errorlevel 1 (
  echo.
  echo S Movies lite setup did not finish. Read the message above.
  pause
)
exit /b %errorlevel%
#SM_PS_BEGIN
$ErrorActionPreference = 'Stop'
$expectedHash = '9b763c987f98739082a6ec6e11962b4dc3eba9f6fa149a291414000f3ed7be5a'
$runtimeUrl = 'https://aka.ms/dotnet/8.0/windowsdesktop-runtime-win-x64.exe'
$folder = Split-Path -Parent $env:SM_BAT

function Test-DesktopRuntime8 {
    $key = 'HKLM:\SOFTWARE\dotnet\Setup\InstalledVersions\x64\sharedfx\Microsoft.WindowsDesktop.App'
    try {
        $names = (Get-ItemProperty -LiteralPath $key -ErrorAction Stop).PSObject.Properties.Name
        if ($names | Where-Object { $_ -like '8.*' }) { return $true }
    } catch { }
    $dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
    if ($dotnet) {
        $listed = & dotnet --list-runtimes 2>$null
        if ($listed -match 'Microsoft\.WindowsDesktop\.App 8\.') { return $true }
    }
    return $false
}

if (-not (Test-DesktopRuntime8)) {
    $message = "This PC is missing the .NET 8 Desktop Runtime (x64), so S Movies lite cannot open.`r`n`r`n" +
        "Install it first (the download address has been copied to your clipboard):`r`n$runtimeUrl`r`n`r`n" +
        "Then double-click this file again. The full S-Movies-2.4.3 zip needs no .NET runtime."
    Write-Host $message
    try { Set-Clipboard -Value $runtimeUrl } catch { }
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show($message, 'S Movies lite: runtime missing') | Out-Null
    } catch { }
    exit 1
}

Write-Host '.NET 8 Desktop Runtime found. Downloading S Movies 2.4.3 lite...'
$mirrors = @(
    'https://cdn.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/s-movies-2.4.3-lite',
    'https://fastly.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/s-movies-2.4.3-lite',
    'https://gcore.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/s-movies-2.4.3-lite',
    'https://gh-proxy.com/https://raw.githubusercontent.com/syf00677/mediastorm-club-checkin/master/s-movies-2.4.3-lite'
)
$encodedPath = Join-Path $env:TEMP 'S-Movies-2.4.3-lite.zip.b64.txt'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$downloaded = $false
foreach ($base in $mirrors) {
    try {
        Write-Host "Trying $base"
        Invoke-WebRequest -Uri "$base/S-Movies-2.4.3-lite.zip.b64.txt" -OutFile $encodedPath -UseBasicParsing -TimeoutSec 300
        if ((Get-Item -LiteralPath $encodedPath).Length -gt 100000) {
            $downloaded = $true
            break
        }
    } catch {
        Write-Host "  mirror failed: $($_.Exception.Message)"
    }
}
if (-not $downloaded) {
    throw 'All download mirrors failed. Check the network, then double-click this file again.'
}

$zipPath = Join-Path $folder 'S-Movies-2.4.3-lite.zip'
$encoded = (Get-Content -LiteralPath $encodedPath -Raw) -replace '\s', ''
[IO.File]::WriteAllBytes($zipPath, [Convert]::FromBase64String($encoded))
$actualHash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actualHash -ne $expectedHash) {
    throw "SHA-256 mismatch (got $actualHash). Delete S-Movies-2.4.3-lite.zip and retry."
}

Expand-Archive -LiteralPath $zipPath -DestinationPath $folder -Force
Write-Host "Done: S Movies.exe extracted to $folder (SHA-256 verified). Starting S Movies..."
Start-Process -FilePath (Join-Path $folder 'S Movies.exe')
