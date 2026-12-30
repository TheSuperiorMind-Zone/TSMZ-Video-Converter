# TSMZ Video Converter PC

**A local-first Windows video workshop for H.265/HEVC conversion and AI upscaling.**

© Copyright by The Superior Mind-Zone.

[Download v0.4.5 (Full Package)](downloads/TSMZ-Video-Converter-PC-v0.4.5-Full.zip) · [Report a problem](https://github.com/TheSuperiorMind-Zone/TSMZ-Video-Converter/issues) · [View releases](https://github.com/TheSuperiorMind-Zone/TSMZ-Video-Converter/releases)

---

## Overview

TSMZ Video Converter is an HTML-first PC application. It opens in your browser and uses a small local Python service to run FFmpeg and, when selected, Real-ESRGAN NCNN/Vulkan.

Your source videos are processed on your own PC. The application does not upload video files to a cloud service. The local interface is bound to `127.0.0.1` and is not intended to be exposed to a network.

There are two processing modes in one interface:

- **H.265 / HEVC Converter** — encode video to MKV using FFmpeg and libx265.
- **AI Upscale + H.265** — extract frames, upscale them with a Real-ESRGAN model, then encode the result to MKV/HEVC.

## Download

**Current PC package: v0.4.5**

[Download TSMZ-Video-Converter-PC-v0.4.5-Full.zip](downloads/TSMZ-Video-Converter-PC-v0.4.5-Full.zip)

The full ZIP contains the HTML interface, local server, processing scripts, Windows installers, documentation and tests. FFmpeg and Real-ESRGAN binaries/model weights are downloaded by the installers; they are not bundled in the source package.

## System requirements

- Windows 10 or Windows 11, 64-bit.
- A writable folder with sufficient free disk space.
- Internet access for the first-time installation of missing components.
- Python 3.10 or newer. The installer installs Python 3.13.17 for the current Windows user when a compatible version is not available.
- FFmpeg, FFprobe and the `libx265` encoder. The installer downloads a portable Windows build from [Gyan.dev](https://www.gyan.dev/ffmpeg/builds/) when needed.
- For AI Upscale: a Vulkan-capable GPU and compatible graphics drivers. Real-ESRGAN installation can complete without proving that Vulkan inference will work on a particular PC.

AI Upscale uses additional disk space for extracted PNG frames. High-resolution or long videos can require substantial temporary storage.

## Install and start

1. Download the full ZIP from the link above.
2. Extract the complete ZIP to a normal writable folder. Do not run it from inside the ZIP archive.
3. Open the extracted application folder.
4. Run **`install-all.bat`**. It checks Python, FFmpeg/FFprobe with libx265, runs the test suite, and installs missing prerequisites. If the installer completes successfully, it starts the local application.
5. Keep the console window open while the application is running. Open the browser address shown by the launcher (default: [http://127.0.0.1:8765](http://127.0.0.1:8765)).

For later sessions, run **`start-windows.bat`** from the application folder.

### Install AI Upscale separately

The all-in-one installer prepares the video conversion prerequisites. To install or refresh the optional Real-ESRGAN engine and its six model pairs, run **`install-ai-upscaler.bat`**. Restart the application after installation.

The AI installer downloads the Windows NCNN/Vulkan package and model files from the [upstream Real-ESRGAN project](https://github.com/xinntao/Real-ESRGAN). The executable and models are installed locally under the application's `tools/` directory.

## How to use

1. Choose **H.265 / HEVC** for compression, or **AI Upscale + H.265** to increase image dimensions before encoding.
2. Select a source video.
3. Choose the available quality, encoding preset and output scale/model settings.
4. Start the task and follow the stage progress in the interface. Tasks can be cancelled.
5. When processing completes, download the resulting MKV file or open the output folder.

### H.265 / HEVC mode

- Encodes to MKV using FFmpeg and `libx265`.
- Offers encoding presets, CRF quality control and Lossless mode.
- Keeps the source frame size and frame rate instead of silently changing them.
- Copies compatible audio, subtitle and attachment streams, and retains metadata/chapter information where the container and streams allow it.
- Verifies the output codec, dimensions and stream counts before marking a job complete.

**CRF is not a target bitrate.** A lower CRF value generally preserves more image quality and produces a larger file. CRF encoding is lossy. Lossless mode preserves the decoded image samples but may produce a file that is much larger and may not reduce storage use.

### AI Upscale mode

Processing pipeline:

`Source video → FFmpeg frame extraction → Real-ESRGAN NCNN/Vulkan → H.265/MKV encoding`

Available model families:

- **Real-ESRGAN x4plus** — general-purpose model; a starting point for live-action footage.
- **Real-ESRNet x4plus** — an alternative general-purpose model.
- **Real-ESRGAN x4plus-anime** — intended for anime-style images.
- **AnimeVideo-v3 x2/x3/x4** — video-oriented anime model variants.

Output scale is selectable at 2×, 3× or 4×. The x4 image models run at their native scale and use Lanczos resizing for 2×/3× output; AnimeVideo-v3 selects the matching native scale model. GPU Tile defaults to Auto; smaller tile values may help on GPUs with limited memory. CRF/preset/Lossless settings apply to the final H.265 encode stage.

## Supported inputs and known limitations

The current AI frame-processing pipeline accepts **SDR 8-bit video**. It rejects inputs that it cannot safely preserve, including:

- HDR PQ/HLG transfer functions.
- High-bit-depth video and video with an alpha channel.
- Inputs with clear signs of variable frame rate (VFR).
- AI jobs containing more than one primary video track.

These restrictions avoid silently discarding bit depth or transparency, applying an unrequested HDR-to-SDR conversion, changing timing, or dropping alternate camera angles. H.265-only mode can preserve multiple primary video tracks when the source and output streams are compatible.

Additional limitations:

- Real-ESRGAN processes frames independently; it does not use temporal context from adjacent video frames. Temporal shimmer/flicker, changing generated details or tile-edge artifacts may occur.
- AI can synthesize plausible detail, but it cannot guarantee recovery of authentic detail that was never captured in the source.
- The current AI output does not retain attached-picture/cover-art streams. Compatible audio, subtitle and separate attachment streams are checked after encoding.
- Temporary PNG frames can consume significant disk space.
- Installing the Real-ESRGAN files does not guarantee that the GPU driver or Vulkan runtime on a specific PC can run inference.

Review a short sample before processing a long video, especially when preserving a particular film grain, face detail or animation linework is important.

## Files and folders

The application creates its working folders beside the scripts:

| Path | Purpose |
| --- | --- |
| `index.html` | Browser interface |
| `server.py` | Local API, uploads, job progress and cancellation |
| `upscale_video.py` | AI frame-upscale and H.265 pipeline |
| `install-all.bat` | First-time prerequisite setup and launch |
| `install-ai-upscaler.bat` | Optional AI engine/model installer |
| `start-windows.bat` | Start the local server and browser interface |
| `run-tests-windows.bat` | Run the test suite on Windows |
| `tools/` | Locally installed FFmpeg and Real-ESRGAN tools |
| `work/` | Temporary uploaded source files and extracted frames |
| `output/` | Completed MKV files |
| `logs/` | Diagnostic logs for failed tasks |

Keep the extracted folder structure intact. Do not copy only the batch files to another location.

## Validation status

The v0.4.5 repository workflow has passed:

- Ubuntu unit and FFmpeg integration tests.
- Windows installer-script syntax checks.
- Windows unit and FFmpeg integration tests.
- Inline JavaScript syntax validation.
- Full-package ZIP generation and archive validation.

CI does not run AI inference on a representative consumer GPU. Actual Vulkan initialization, model inference, performance, long-video reliability and playback should still be validated on the target PC. A successful CI run is not a certification for every GPU/driver combination.

Run tests manually from the application folder:

```bat
run-tests-windows.bat
```

Or:

```powershell
python -m unittest discover -s tests -v
```

## Third-party software and copyright

© Copyright by The Superior Mind-Zone applies to the original TSMZ application code, interface, project-specific scripts and documentation. It does not claim ownership of third-party software, model weights, trademarks or assets.

The installers retrieve third-party components from their respective upstream project or distributor:

- [Python](https://www.python.org/downloads/windows/) — Python Software Foundation terms.
- [FFmpeg / FFprobe Windows build](https://www.gyan.dev/ffmpeg/builds/) — FFmpeg and distributor terms for the selected build.
- [libx265](https://www.videolan.org/developers/x265.html) — x265 project terms.
- [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) and its NCNN/Vulkan release — upstream project and model terms.

Third-party components are not relicensed by The Superior Mind-Zone. Review their applicable terms before installing, modifying or redistributing them. The TSMZ copyright notice is not a permissive open-source license and does not grant blanket permission to reuse or redistribute original TSMZ material.

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the component notice.

## Tiếng Việt

**TSMZ Video Converter PC** là công cụ HTML-first chạy trên Windows, xử lý video trực tiếp trên máy tính thông qua Python, FFmpeg/libx265 và tùy chọn Real-ESRGAN NCNN/Vulkan. Video nguồn không được tải lên cloud bởi ứng dụng.

### Tải và cài đặt

1. Tải [gói đầy đủ v0.4.5](downloads/TSMZ-Video-Converter-PC-v0.4.5-Full.zip).
2. Giải nén toàn bộ ZIP vào thư mục có quyền ghi.
3. Chạy `install-all.bat` lần đầu. Bộ cài tự kiểm tra/cài Python và FFmpeg có libx265, sau đó chạy test.
4. Giữ cửa sổ console mở và truy cập [http://127.0.0.1:8765](http://127.0.0.1:8765).
5. Các lần sau chạy `start-windows.bat`. Muốn dùng AI Upscale, chạy thêm `install-ai-upscaler.bat` nếu engine chưa được cài.

### Hai chế độ xử lý

- **H.265/HEVC:** chuyển mã sang MKV, tùy chỉnh preset, CRF hoặc Lossless; giữ các luồng phụ tương thích và hậu kiểm đầu ra.
- **AI Upscale + H.265:** Real-ESRGAN xử lý từng frame, hỗ trợ scale 2×/3×/4× rồi mã hóa H.265.

AI hiện chỉ nhận video SDR 8-bit và từ chối HDR PQ/HLG, nguồn bit-depth cao, alpha, VFR có dấu hiệu rõ hoặc nhiều video track chính trong chế độ AI. Do xử lý từng frame độc lập, có thể xảy ra flicker hoặc chi tiết thay đổi giữa các frame. AI không thể cam kết khôi phục chính xác chi tiết gốc đã mất.

### Kiểm thử và giới hạn

CI trên Ubuntu và Windows đã chạy thành công cho unit/integration tests, kiểm tra JavaScript và đóng gói ZIP. CI không thay thế việc kiểm tra Vulkan/GPU inference trên máy thật. Cần kiểm tra driver, model, video dài và phát lại trước khi dùng cho tác vụ quan trọng.

### Bản quyền

© Copyright by The Superior Mind-Zone áp dụng cho mã nguồn, giao diện, script và tài liệu gốc của TSMZ. FFmpeg, libx265, Real-ESRGAN, Python và các thành phần bên thứ ba vẫn thuộc quyền và điều khoản riêng của chủ sở hữu tương ứng. Xem [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).


## Mobile HTML interface

[Download full public source ZIP](https://github.com/TheSuperiorMind-Zone/TSMZ-Video-Converter/archive/refs/heads/main.zip) (includes the PC project and the Mobile HTML port).

The repository also includes a responsive Android-oriented HTML interface, separate from the Windows PC entry point:

- **[Open the Mobile HTML source](mobile/index.html)**
- **[Mobile package notes](mobile/README.md)**

The Mobile folder contains the interface only. It is not an APK or a standalone encoder. It does not ask Android users to run Windows batch files or claim that WorkManager, MKV output, or HEVC post-validation is universally available. Video processing still requires a compatible existing processing host (the PC API endpoints or an Android host implementing the `TSMZ` bridge). The Mobile HTML does not bundle an encoder, AI models, or a new backend.

