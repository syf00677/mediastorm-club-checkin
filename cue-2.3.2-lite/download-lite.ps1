# Cue 2.3.2 lite installer: checks the .NET 8 Desktop Runtime first
# (missing runtime = double-click appears to do nothing), then downloads
# the lite zip from a domestic mirror, verifies SHA-256 and extracts it.
$ErrorActionPreference = 'Stop'
$zipHash = '68a1fa858cb6afaacc0f19a4a667609bcf64ac738ef40fdf8ab2cefeb4cf13a6'
$runtimeUrl = 'https://aka.ms/dotnet/8.0/windowsdesktop-runtime-win-x64.exe'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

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
           "Then run this script again. Or use the full Cue-2.3.2 zip, which needs no runtime."
    Write-Host $msg
    try { Set-Clipboard -Value $runtimeUrl } catch { }
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show($msg, 'Cue lite: runtime missing') | Out-Null
    } catch { }
    exit 1
}
Write-Host '.NET 8 Desktop Runtime found.'

$mirrors = @(
    'https://cdn.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.2-lite',
    'https://fastly.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.2-lite',
    'https://gcore.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.2-lite',
    'https://gh-proxy.com/https://raw.githubusercontent.com/syf00677/mediastorm-club-checkin/master/cue-2.3.2-lite'
)
$tmp = Join-Path $env:TEMP 'Cue-2.3.2-lite.zip.b64.txt'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$fetched = $false
foreach ($base in $mirrors) {
    try {
        Write-Host "Trying $base"
        Invoke-WebRequest -Uri "$base/Cue-2.3.2-lite.zip.b64.txt" -OutFile $tmp -UseBasicParsing -TimeoutSec 300
        if ((Get-Item $tmp).Length -gt 100000) { $fetched = $true; break }
    } catch { Write-Host "  mirror failed: $($_.Exception.Message)" }
}
if (-not $fetched) { throw 'All mirrors failed. Check the network and retry.' }

$zipPath = Join-Path $here 'Cue-2.3.2-lite.zip'
$clean = (Get-Content $tmp -Raw) -replace '\s', ''
[IO.File]::WriteAllBytes($zipPath, [Convert]::FromBase64String($clean))
$actual = (Get-FileHash $zipPath -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $zipHash) { throw "SHA-256 mismatch (got $actual). Delete and retry." }
Expand-Archive -Path $zipPath -DestinationPath $here -Force
Write-Host "Done: Cue.exe extracted to $here (SHA-256 verified). Double-click Cue.exe to start."
