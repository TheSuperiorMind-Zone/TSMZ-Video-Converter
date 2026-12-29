# AI Upscale — integrated PC mode

© Copyright by The Superior Mind-Zone. Original TSMZ integration, application code and documentation.

AI Upscale is a processing option inside the main Video Converter HTML interface.

## Setup

1. Install Python 3.10+ and FFmpeg with libx265.
2. Run install-ai-upscaler.bat once. It downloads the upstream portable Real-ESRGAN NCNN/Vulkan Windows archive and model files into tools/realesrgan.
3. Restart start-windows.bat.
4. Choose AI Upscale + H.265 in the app. The status checks that the executable and model files exist; actual Vulkan/GPU initialization is checked when the first job starts.

## Processing pipeline

Source video -> FFmpeg frame extraction -> Real-ESRGAN NCNN/Vulkan -> H.265/MKV encode.

The application reports extraction, per-frame inference and encode progress separately; it reads the upstream executable's per-image completion messages without repeatedly scanning the full frame directory. Cancellation is checked independently of the output reader. It requires all four selectable model `.param`/`.bin` pairs to be present after installation. AI mode rejects sources with more than one primary video stream rather than silently dropping alternate camera angles. Cancellation is cooperative across each external process. Output is finalized only after FFprobe confirms the expected dimensions and retained audio/subtitle/attachment stream counts.

## Model and quality settings

- Real-ESRGAN general is the starting choice for live-action footage.
- Real-ESRNet is an alternate general-image model.
- Anime-image and AnimeVideo-v3 are intended for animation content.
- Scale supports 2x, 3x and 4x.
- GPU Tile defaults to Auto. Smaller tile values can reduce GPU memory pressure.
- Final H.265 CRF/preset/lossless settings apply only to the encode stage.
- 4:2:2 and 4:4:4 source chroma sampling is retained where the source uses it.

## Supported input

The current AI frame workflow accepts SDR 8-bit video. It refuses PQ/HLG HDR transfer functions, high-bit-depth and alpha video, and likely variable-frame-rate input rather than silently dropping precision/transparency, changing HDR tone or shifting timestamps. The primary video stream is selected; embedded cover-art streams are ignored. Source display rotation is applied to the extracted frames so the final AI output is upright.

## Known AI limitation

Real-ESRGAN is an image model applied independently to video frames. It can synthesize plausible detail, but cannot guarantee recovery of authentic source detail and may create temporal shimmer/flicker between adjacent frames. Review short footage before relying on a long encode.

Temporary extracted PNG frames can consume substantial disk space. Keep enough free space on the output drive. The portable engine is installed locally; it is not bundled into this source tree.

Embedded attached-cover artwork is not carried into the current output file. H.265-only mode maps and checks every primary video track. The built-in tests can be run with `run-tests-windows.bat`; they do not execute GPU inference. Full Windows execution, Vulkan inference, long-video reliability, A/V/subtitle preservation and playback are not yet certified. The development branch must pass the subsequent Windows/GPU validation round before a release is declared stable.
