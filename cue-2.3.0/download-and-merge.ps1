# Cue 2.3.0 (full, self-contained) domestic mirror downloader.
# jsDelivr first, gh-proxy fallback. Merges 13 base64 parts, verifies SHA-256.
$ErrorActionPreference = 'Stop'
$expectedHash = 'fef7f9042e5426acc8cc367f87c59e7fd837184fe7d85e41a9af5e783e614822'
$expectedSize = 72321433
$bases = @(
  'https://cdn.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.0',
  'https://fastly.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.0',
  'https://gcore.jsdelivr.net/gh/syf00677/mediastorm-club-checkin@master/cue-2.3.0',
  'https://gh-proxy.com/https://raw.githubusercontent.com/syf00677/mediastorm-club-checkin/master/cue-2.3.0'
)
$outDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$outFile = Join-Path $outDir 'Cue-2.3.0.exe'
$tmp = Join-Path $env:TEMP 'cue230-parts'
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ms = New-Object System.IO.MemoryStream
foreach ($i in 1..13) {
  $name = 'part-{0:D2}.b64.txt' -f $i
  $dest = Join-Path $tmp $name
  $ok = $false
  foreach ($base in $bases) {
    try {
      Write-Host "Downloading $name from $base ..."
      Invoke-WebRequest -Uri "$base/$name" -OutFile $dest -UseBasicParsing -TimeoutSec 600
      if ((Get-Item $dest).Length -gt 100000) { $ok = $true; break }
    } catch { Write-Host "  failed: $($_.Exception.Message)" }
  }
  if (-not $ok) { throw "Part $name download failed from all mirrors." }
  $b64 = (Get-Content $dest -Raw) -replace '\s', ''
  $bytes = [Convert]::FromBase64String($b64)
  $ms.Write($bytes, 0, $bytes.Length)
  Write-Host "  merged $($bytes.Length) bytes"
}
$all = $ms.ToArray()
if ($all.Length -ne $expectedSize) { throw "Size mismatch: $($all.Length) vs $expectedSize" }
[IO.File]::WriteAllBytes($outFile, $all)
$hash = (Get-FileHash $outFile -Algorithm SHA256).Hash.ToLower()
if ($hash -ne $expectedHash) { throw "SHA-256 mismatch: $hash" }
Write-Host "OK: $outFile ($($all.Length) bytes, SHA-256 verified)"
