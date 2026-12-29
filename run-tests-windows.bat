@echo off
rem © Copyright by The Superior Mind-Zone — TSMZ Windows test runner.
setlocal
cd /d "%~dp0"
set "PATH=%~dp0tools\ffmpeg\bin;%LOCALAPPDATA%\Programs\Python\Python313;%LOCALAPPDATA%\Programs\Python\Python313\Scripts;%LOCALAPPDATA%\Programs\Python\Launcher;%PATH%"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
  if not errorlevel 1 (
    py -3 -m unittest discover -s tests -v
    goto :finish
  )
)
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer is not installed or not in PATH.
  if not defined TSMZ_NO_PAUSE pause
  endlocal & exit /b 1
)
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer is required.
  python --version
  if not defined TSMZ_NO_PAUSE pause
  endlocal & exit /b 1
)
python -m unittest discover -s tests -v
:finish
if errorlevel 1 (
  set "TEST_EXIT=1"
  echo.
  echo One or more tests failed. Review the output above.
) else (
  set "TEST_EXIT=0"
  echo.
  echo Tests passed in this environment.
)
if not defined TSMZ_NO_PAUSE pause
endlocal & exit /b %TEST_EXIT%
