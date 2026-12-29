@echo off
rem © Copyright by The Superior Mind-Zone — TSMZ command-line AI Upscale runner.
setlocal
if "%~1"=="" (
  echo Drag a video file onto this script, or:
  echo run-ai-upscale-windows.bat input.mkv output_upscaled.mkv [2^|4]
  pause
  exit /b 2
)
set "INPUT=%~1"
if "%~2"=="" (set "OUTPUT=%~dpn1_AI4x.mkv") else (set "OUTPUT=%~2")
set "SCALE=4"
if not "%~3"=="" set "SCALE=%~3"
python "%~dp0upscale_video.py" "%INPUT%" "%OUTPUT%" --engine "%~dp0tools\realesrgan\realesrgan-ncnn-vulkan.exe" --scale %SCALE%
if errorlevel 1 pause
endlocal
