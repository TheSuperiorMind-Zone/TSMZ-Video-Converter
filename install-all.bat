@echo off
rem © Copyright by The Superior Mind-Zone — TSMZ Video Converter all-in-one installer.
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title TSMZ Video Converter - All-in-One Setup
echo ============================================================
echo  TSMZ VIDEO CONVERTER - ALL-IN-ONE PC SETUP
echo  Python + FFmpeg/libx265 + Real-ESRGAN NCNN/Vulkan
echo ============================================================
echo.
echo Missing components are downloaded from official sources.
echo WinGet / Microsoft Store is NOT required.
echo.
call :refresh_path

echo [1/4] Checking Python 3.10 or newer...
call :check_python
if errorlevel 1 (
  echo Python is missing or too old. Installing Python 3.13.17 directly...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-prerequisites.ps1" -Component Python
  if errorlevel 1 (
    echo [ERROR] Direct Python installation failed. See the diagnostic above.
    goto :failed
  )
  call :refresh_path
  call :check_python
  if errorlevel 1 (
    echo [ERROR] Python installation finished, but Python 3.10+ is not callable.
    echo Close this window, open a new terminal, and retry once.
    goto :failed
  )
  echo [OK] Python is installed and callable.
) else (
  echo [SKIP] Compatible Python is already installed.
)

echo.
echo [2/4] Checking FFmpeg, FFprobe and the libx265 encoder...
call :check_ffmpeg
if errorlevel 1 (
  echo FFmpeg with libx265 is missing. Installing the official Gyan essentials ZIP...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-prerequisites.ps1" -Component FFmpeg
  if errorlevel 1 (
    echo [ERROR] Direct FFmpeg installation failed. See the diagnostic above.
    goto :failed
  )
  call :refresh_path
  call :check_ffmpeg
  if errorlevel 1 (
    echo [ERROR] FFmpeg/FFprobe/libx265 did not pass the post-install check.
    goto :failed
  )
  echo [OK] FFmpeg, FFprobe and libx265 are ready.
) else (
  echo [SKIP] FFmpeg, FFprobe and libx265 are already ready.
)

echo.
echo [3/4] Checking Real-ESRGAN and all model files...
call :check_ai
if errorlevel 1 (
  echo AI engine or one or more model files are missing. Installing them now...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-ai-upscaler.ps1"
  if errorlevel 1 (
    echo [ERROR] Real-ESRGAN installation failed.
    goto :failed
  )
  call :check_ai
  if errorlevel 1 (
    echo [ERROR] AI installation completed but one or more required files are still missing.
    goto :failed
  )
) else (
  echo [SKIP] Real-ESRGAN executable and all six model pairs (12 files) are already installed.
)

echo.
echo [4/4] Running the PC test suite...
call :check_python
if errorlevel 1 goto :failed
set "TSMZ_NO_PAUSE=1"
call "%~dp0run-tests-windows.bat"
set "TEST_EXIT=!ERRORLEVEL!"
set "TSMZ_NO_PAUSE="
if not "!TEST_EXIT!"=="0" (
  echo [ERROR] One or more application tests failed.
  echo Review the test output above before starting conversion jobs.
  goto :failed
)

echo.
echo ============================================================
echo  INSTALLATION AND LOCAL TESTS COMPLETED
echo  Python: ready
echo  FFmpeg/FFprobe + libx265: ready
echo  Real-ESRGAN NCNN/Vulkan + models: installed
echo  PC test suite: passed
echo ============================================================
echo Starting TSMZ Video Converter...
start "TSMZ Video Converter" cmd /c ""%~dp0start-windows.bat""
goto :success

:check_python
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
  if not errorlevel 1 exit /b 0
)
where python >nul 2>nul
if not errorlevel 1 (
  python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
  if not errorlevel 1 exit /b 0
)
exit /b 1

:check_ffmpeg
where ffmpeg >nul 2>nul
if errorlevel 1 exit /b 1
where ffprobe >nul 2>nul
if errorlevel 1 exit /b 1
set "ENCODER_CHECK=%TEMP%\tsmz-ffmpeg-encoders-%RANDOM%.txt"
ffmpeg -hide_banner -encoders > "!ENCODER_CHECK!" 2>&1
if errorlevel 1 (
  del /q "!ENCODER_CHECK!" >nul 2>nul
  exit /b 1
)
findstr /i /c:"libx265" "!ENCODER_CHECK!" >nul
set "ENCODER_RESULT=!ERRORLEVEL!"
del /q "!ENCODER_CHECK!" >nul 2>nul
if not "!ENCODER_RESULT!"=="0" exit /b 1
exit /b 0

:check_ai
if not exist "tools\realesrgan\realesrgan-ncnn-vulkan.exe" exit /b 1
set "MODEL_DIR=tools\realesrgan\models"
for %%M in (realesrgan-x4plus realesrnet-x4plus realesrgan-x4plus-anime realesr-animevideov3-x2 realesr-animevideov3-x3 realesr-animevideov3-x4) do (
  for %%E in (.param .bin) do (
    if not exist "!MODEL_DIR!\%%M%%E" exit /b 1
    for %%F in ("!MODEL_DIR!\%%M%%E") do if %%~zF LEQ 0 exit /b 1
  )
)
exit /b 0

:refresh_path
set "PATH=%~dp0tools\ffmpeg\bin;%LOCALAPPDATA%\Programs\Python\Python313;%LOCALAPPDATA%\Programs\Python\Python313\Scripts;%LOCALAPPDATA%\Programs\Python\Launcher;%PATH%"
set "REFRESH_PATH_FILE=%TEMP%\tsmz-refresh-path.txt"
powershell -NoProfile -Command "$machine=[Environment]::GetEnvironmentVariable('Path','Machine'); $user=[Environment]::GetEnvironmentVariable('Path','User'); [IO.File]::WriteAllText($env:TEMP+'\tsmz-refresh-path.txt',($user+';'+$machine))" >nul 2>nul
if exist "%REFRESH_PATH_FILE%" (
  set /p "REFRESHED_PATH="<"%REFRESH_PATH_FILE%"
  if defined REFRESHED_PATH set "PATH=%~dp0tools\ffmpeg\bin;%LOCALAPPDATA%\Programs\Python\Python313;%LOCALAPPDATA%\Programs\Python\Python313\Scripts;%LOCALAPPDATA%\Programs\Python\Launcher;!REFRESHED_PATH!;%PATH%"
  del /q "%REFRESH_PATH_FILE%" >nul 2>nul
)
exit /b 0

:failed
echo.
echo ============================================================
echo  SETUP FAILED - no conversion job was started.
echo  Fix the reported prerequisite or installer error and retry.
echo ============================================================
pause
exit /b 1

:success
exit /b 0
