# Cue 2.3.0 full (self-contained) — parts NOT uploaded

The 72,321,433-byte self-contained exe could not be split-uploaded here:
the GitHub connector rejects request bodies above a few MB (HTTP 413 at
8.1 MB and 14.9 MB parts), and it has no Release-asset upload tool.

Use instead:
- Domestic fast: ../cue-2.3.0-lite/ (framework-dependent, ~0.9 MB via
  jsDelivr; needs .NET 8 Desktop Runtime x64 + WebView2 Runtime).
- Full exe: muse.ai direct link from the release report
  (SHA-256 fef7f9042e5426acc8cc367f87c59e7fd837184fe7d85e41a9af5e783e614822).
- Or upload Cue-2.3.0.exe to a GitHub Release manually, then download via
  https://gh-proxy.com/<release-asset-url> (mirror verified 2026-12-30).

download-and-merge.* in this folder only works if the 13 part-*.b64.txt
files are added later; they are not in the repo.
