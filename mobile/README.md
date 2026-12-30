# TSMZ Video Converter — Mobile HTML UI

© Copyright by The Superior Mind-Zone.

This folder contains the Android-oriented responsive HTML interface ported from the PC interface.

## Files

- `index.html` — mobile-responsive interface. The PC processing JavaScript and conversion workflow are retained; mobile CSS is added as a separate presentation layer.

## Important

- This is the HTML interface package, not an APK and not a standalone video encoder.
- It does not require or instruct users to run Windows `.bat` files on Android.
- It does not claim that WorkManager, a specific output container, or HEVC post-validation is available in every mobile runtime.
- Actual conversion requires a compatible processing host: the existing API endpoints used by the PC version, or an Android host that implements the `TSMZ` JavaScript bridge.
- The mobile page does not bundle FFmpeg, Kvazaar, AI models, or a new backend.

For source and project details, see the repository README.
