@echo off
rem © Copyright by The Superior Mind-Zone — TSMZ AI Upscale installer launcher.
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-ai-upscaler.ps1"
if errorlevel 1 (
  echo.
  echo AI Upscaler installation failed. Check the message above.
) else (
  echo.
  echo AI Upscaler is ready. Restart start-windows.bat if it is already running.
)
pause
endlocal
