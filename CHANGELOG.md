# Changelog

## v0.4.5 — PC Full Package

- Published the full HTML-first Windows PC package with H.265/HEVC conversion and optional AI Upscale in one interface.
- Added a full-package ZIP containing the application source, installers, documentation and automated tests.
- Added and refined the Windows all-in-one prerequisite installer and optional Real-ESRGAN NCNN/Vulkan installer.
- Improved startup folder discovery and diagnostics when the launcher is placed in a parent folder.
- Added validation for H.265 output dimensions, codec and stream preservation.
- Improved AI job progress, cancellation, model validation and diagnostic log handling.
- Added public documentation for supported inputs, installation, known limitations, copyright and third-party components.

### Validation notes

The repository CI checks Python unit and FFmpeg integration tests on Ubuntu and Windows, PowerShell installer syntax, inline JavaScript syntax and ZIP integrity. CI does not certify GPU/Vulkan inference or performance on every target PC.
