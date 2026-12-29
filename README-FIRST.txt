TSMZ VIDEO CONVERTER PC — FULL PACKAGE v0.4.5
© Copyright by The Superior Mind-Zone.
================================================

This is the FULL application package, not a hotfix overlay.

INSTALL / FIRST RUN
1. Extract the entire ZIP into a normal writable folder.
   Example: C:\Users\<your-user>\Downloads\TSMZ-Video-Converter-PC\
2. Open the extracted folder.
3. Run install-all.bat.
   The installer checks Python, FFmpeg/FFprobe with libx265, and the test suite.
   It installs missing prerequisites and starts the local web application.
4. Keep the startup console open while using the converter.

SUBSEQUENT RUNS
- Run start-windows.bat from the extracted application folder.
- If the BAT is copied to a parent folder such as Downloads, it searches below
  that folder for a directory containing BOTH server.py and index.html.
- The interface is local: http://127.0.0.1:8765

AI UPSCALE
- Run install-ai-upscaler.bat if the AI engine/models have not been installed.
- The Real-ESRGAN NCNN/Vulkan executable and six models are downloaded by the
  installer; they are not bundled into this ZIP.

PACKAGE CONTENTS
- HTML interface and local Python server
- H.265/HEVC conversion and AI Upscale pipeline
- Windows all-in-one and AI installers
- prerequisite installation scripts
- Windows test runner and test suite
- README and third-party notices

NOTES
- Keep the whole folder structure intact; do not extract only the BAT files.
- Do not run the application directly from inside the ZIP.
- PC build only. Android packaging is a separate later step.
