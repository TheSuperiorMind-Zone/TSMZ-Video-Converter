# AI Upscale — PC mode

© Copyright by The Superior Mind-Zone.

AI Upscale is an optional processing mode in the TSMZ Video Converter HTML interface. It runs locally on Windows and uses the Real-ESRGAN NCNN/Vulkan executable to process extracted video frames before FFmpeg encodes the result to H.265/MKV.

## Installation

1. Complete the main application setup with `install-all.bat`.
2. Run `install-ai-upscaler.bat` to download the portable Real-ESRGAN NCNN/Vulkan Windows package and six model pairs.
3. Restart the application with `start-windows.bat`.
4. Select **AI Upscale + H.265** and check the engine status before starting a job.

The installer verifies the executable and all twelve model files. A successful installation only confirms that the files are present; Vulkan initialization and model inference must still be tested on the target PC.

## Processing pipeline

`Source video → FFmpeg frame extraction → Real-ESRGAN NCNN/Vulkan → H.265/MKV encoding`

The interface reports extraction, per-frame inference and encode progress separately. Tasks can be cancelled. Output is finalized only after FFprobe verifies the expected output dimensions and compatible audio, subtitle and attachment stream counts.

## Models and settings

- **Real-ESRGAN x4plus** — general-purpose image model; a starting point for live-action footage.
- **Real-ESRNet x4plus** — an alternative general-purpose model.
- **Real-ESRGAN x4plus-anime** — intended for anime-style content.
- **AnimeVideo-v3 x2, x3 and x4** — scale-specific models intended for anime video.

Output scale supports 2×, 3× and 4×. The three x4 image models run at native 4× and use Lanczos resizing for 2×/3× output. AnimeVideo-v3 selects the matching native x2/x3/x4 model. GPU Tile defaults to Auto; smaller values can reduce GPU memory demand. CRF, preset and Lossless settings apply to the final H.265 encode stage.

## Supported input

The current AI frame workflow accepts SDR 8-bit video. It rejects PQ/HLG HDR, high-bit-depth video, alpha video, inputs with clear signs of variable frame rate (VFR), and jobs with more than one primary video track.

These checks are intended to avoid silently discarding bit depth or transparency, changing HDR appearance, shifting timestamps or dropping alternate camera angles. Source display rotation is applied to extracted frames so the final output is upright.

## Quality and limitations

Real-ESRGAN is an image model applied independently to video frames; it does not use temporal context from adjacent frames. Temporal shimmer/flicker, changing generated details and tile-edge artifacts may occur. The model can synthesize plausible detail but cannot guarantee recovery of authentic source detail that was never captured.

Temporary extracted PNG frames can require substantial disk space, particularly for long or high-resolution videos. Embedded attached-cover artwork is not retained in the current AI output. Compatible audio, subtitle and separate attachment streams are checked after encoding.

The automated tests do not run GPU inference. Validate Vulkan, model execution, playback and a representative short sample on the target PC before processing long or important footage.
