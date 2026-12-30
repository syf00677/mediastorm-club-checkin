# Cue 2.3.0 lite (framework-dependent, ~0.9MB download).
# Requires .NET 8 Desktop Runtime x64 + WebView2 Runtime on the PC.
$ErrorActionPreference = 'Stop'
$expectedHash = '49ed1ac49c86d3de57b2e80515e7908d6b1439511a8ded62cd2bcd0d4ae78a15'
$bases = @(
  'https://cdn.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.0-lite',
  'https://fastly.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.0-lite',
  'https://gcore.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.0-lite',
  'https://gh-proxy.com/https://raw.githubusercontent.com/syf00677/mediastorm-club-checkin/master/cue-2.3.0-lite'
)
$outDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmpFile = Join-Path $env:TEMP 'Cue-2.3.0-lite.zip.b64.txt'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ok = $false
foreach ($base in $bases) {
  try {
    Write-Host "Downloading from $base ..."
    Invoke-WebRequest -Uri "$base/Cue-2.3.0-lite.zip.b64.txt" -OutFile $tmpFile -UseBasicParsing -TimeoutSec 300
    if ((Get-Item $tmpFile).Length -gt 100000) { $ok = $true; break }
  } catch { Write-Host "  failed: $($_.Exception.Message)" }
}
if (-not $ok) { throw 'Download failed from all mirrors.' }
$b64 = (Get-Content $tmpFile -Raw) -replace '\s', ''
$zipPath = Join-Path $outDir 'Cue-2.3.0-lite.zip'
[IO.File]::WriteAllBytes($zipPath, [Convert]::FromBase64String($b64))
$hash = (Get-FileHash $zipPath -Algorithm SHA256).Hash.ToLower()
if ($hash -ne $expectedHash) { throw "SHA-256 mismatch: $hash" }
Expand-Archive -Path $zipPath -DestinationPath $outDir -Force
Write-Host "OK: Cue.exe + WebView2Loader.dll extracted to $outDir (SHA-256 verified)"
Write-Host 'Requires .NET 8 Desktop Runtime x64: https://aka.ms/dotnet/8.0/windowsdesktop-runtime-win-x64.exe'
