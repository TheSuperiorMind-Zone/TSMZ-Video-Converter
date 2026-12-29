@echo off
rem © Copyright by The Superior Mind-Zone — TSMZ HTML workspace launcher.
setlocal EnableExtensions EnableDelayedExpansion
set "APP_DIR=%~dp0"

rem The hotfix may have been extracted into Downloads instead of the app root.
rem Locate the actual app folder by finding server.py beside index.html.
if not exist "%APP_DIR%server.py" (
  echo [INFO] Looking for the application folder under:
  echo %~dp0
  for /r "%~dp0" %%F in (server.py) do (
    if exist "%%~dpFindex.html" (
      set "APP_DIR=%%~dpF"
      goto :app_found
    )
  )
)

:app_found
if not exist "%APP_DIR%server.py" (
  echo.
  echo [ERROR] Could not find server.py and index.html in the same folder.
  echo This startup hotfix is not the full application package.
  echo Extract the full TSMZ Video Converter PC package, then put this file
  echo inside the application folder beside server.py and index.html.
  set "APP_EXIT=2"
  goto :server_stopped
)

cd /d "%APP_DIR%"
set "PATH=%APP_DIR%tools\ffmpeg\bin;%LOCALAPPDATA%\Programs\Python\Python313;%LOCALAPPDATA%\Programs\Python\Python313\Scripts;%LOCALAPPDATA%\Programs\Python\Launcher;%PATH%"

echo ============================================================
echo  TSMZ VIDEO CONVERTER - STARTUP
echo ============================================================
echo App folder: %APP_DIR%
echo.

where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
  if not errorlevel 1 (
    echo [OK] Python launcher found. Starting server with py -3...
    echo Keep this window open while the converter is running.
    echo.
    py -3 server.py
    set "APP_EXIT=!ERRORLEVEL!"
    goto :server_stopped
  )
)

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python 3.10 or newer is not installed or not in PATH.
  echo Run install-all.bat to install the required components.
  set "APP_EXIT=9009"
  goto :server_stopped
)

python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python 3.10 or newer is required.
  python --version
  set "APP_EXIT=1"
  goto :server_stopped
)

echo [OK] Python found. Starting server with python...
echo Keep this window open while the converter is running.
echo.
python server.py
set "APP_EXIT=!ERRORLEVEL!"

:server_stopped
echo.
if "!APP_EXIT!"=="0" (
  echo [INFO] The server process has ended normally.
) else (
  echo [ERROR] The server process exited with code !APP_EXIT!.
)
echo The startup window is being kept open so the error can be read.
echo Check the message above before trying again.
echo.
pause
endlocal & exit /b %APP_EXIT%
