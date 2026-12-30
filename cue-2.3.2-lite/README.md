# Cue 2.3.2 lite (framework-dependent)

Zip: 697,388 bytes, SHA-256
`68a1fa858cb6afaacc0f19a4a667609bcf64ac738ef40fdf8ab2cefeb4cf13a6`,
base64-encoded here for jsDelivr / gh-proxy download. Contains Cue.exe +
WebView2Loader.dll.

Requires .NET 8 Desktop Runtime x64
(https://aka.ms/dotnet/8.0/windowsdesktop-runtime-win-x64.exe) and the
WebView2 Runtime. The download script checks for the .NET runtime first
and pops up the download address if it is missing.

Usage: download `download-lite.bat.txt` and `download-lite.ps1` into the
same folder, rename the .txt to .bat, double-click it. It downloads,
verifies SHA-256 and extracts Cue.exe next to the script.

2.3.2 fixes "double-click does nothing": first log line before any init,
second double-click always shows feedback, startup crashes pop a dialog
naming %AppData%\Cue\cue.log.
