# Cue 2.3.3 lite (framework-dependent)

Zip: 700,745 bytes, SHA-256
`bdcb0fbd21047112225b89b25c7e6c420987ba26597d1eb63a4d5737e4815960`,
base64-encoded here for jsDelivr / gh-proxy download. Contains Cue.exe +
WebView2Loader.dll. Requires .NET 8 Desktop Runtime x64 and WebView2 Runtime.

Usage: download `download-lite.bat.txt` and `download-lite.ps1` into the
same folder, rename the .txt to .bat, double-click it.

2.3.3 fixes Quark QR verify (drive status=200/code=0 misread as failure,
login cookies widened to .quark.cn) and Guangya post-scan bounce to the
official login page (verify retries, tokens persist, deep sub parsing).
