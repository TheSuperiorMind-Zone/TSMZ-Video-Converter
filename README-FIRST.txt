TSMZ VIDEO CONVERTER PC — FULL PACKAGE v0.4.5
© Copyright by The Superior Mind-Zone.
================================================

PROJECT DOCUMENTATION
- Read README.md for the full public product guide, installation instructions,
  supported inputs, feature details, known limitations and third-party notices.
- AI-UPSCALE.md describes the optional Real-ESRGAN processing mode.

INSTALL / FIRST RUN
1. Extract the entire ZIP to a normal writable folder.
2. Open the extracted application folder.
3. Run install-all.bat.
   The installer checks Python and FFmpeg/FFprobe with libx265, installs missing
   prerequisites and runs the Windows test suite.
4. Keep the startup console open while using the local browser interface.
   Default address: http://127.0.0.1:8765

SUBSEQUENT RUNS
- Run start-windows.bat from the extracted application folder.

OPTIONAL AI UPSCALE
- Run install-ai-upscaler.bat to install the Real-ESRGAN NCNN/Vulkan engine
  and its six model pairs.
- Restart start-windows.bat after installing the AI engine.
- A successful model installation does not guarantee Vulkan compatibility
  with every GPU or graphics driver.

IMPORTANT
- Keep the complete folder structure intact.
- Do not run the application from inside the ZIP.
- Video processing is performed locally on the PC; installers need internet
  access to download missing components.
- PC build only. Android packaging is a separate later step.

© Copyright by The Superior Mind-Zone.
