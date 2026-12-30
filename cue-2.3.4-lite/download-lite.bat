@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0download-lite.ps1"
if errorlevel 1 (
  echo.
  echo Cue lite setup did not finish. Read the message above.
)
pause
