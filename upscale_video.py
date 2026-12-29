#!/usr/bin/env python3
"""Local Real-ESRGAN frame upscaling and H.265 reassembly for TSMZ Video Converter.

© Copyright by The Superior Mind-Zone. Original TSMZ pipeline implementation.
"""
from __future__ import annotations

import argparse
import json
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ALLOWED_MODELS = {
    "realesrgan-x4plus",
    "realesrnet-x4plus",
    "realesrgan-x4plus-anime",
    "realesr-animevideov3",
}
NATIVE_MODEL_SCALE = 4


def model_native_scale_and_stem(model_name: str, requested_scale: int) -> tuple[int, str]:
    if model_name not in ALLOWED_MODELS:
        raise ValueError("Model AI không được hỗ trợ.")
    if requested_scale not in {2, 3, 4}:
        raise ValueError("Scale đầu ra chỉ nhận 2x, 3x hoặc 4x.")
    if model_name == "realesr-animevideov3":
        return requested_scale, f"{model_name}-x{requested_scale}"
    return NATIVE_MODEL_SCALE, model_name


def final_resize_filter(
    frame_width: int, frame_height: int,
    requested_scale: int, native_scale: int = NATIVE_MODEL_SCALE
) -> str | None:
    """Resize to requested dimensions only when they differ from model-native scale."""
    if frame_width <= 0 or frame_height <= 0:
        raise ValueError("Kích thước frame không hợp lệ.")
    if requested_scale not in {2, 3, 4} or native_scale not in {2, 3, 4}:
        raise ValueError("Scale đầu ra/model chỉ nhận 2x, 3x hoặc 4x.")
    if requested_scale == native_scale:
        return None
    return (
        f"scale={frame_width * requested_scale}:"
        f"{frame_height * requested_scale}:flags=lanczos"
    )


def find_tool(name: str) -> str:
    found = shutil.which(name) or shutil.which(name + ".exe")
    if not found:
        raise RuntimeError(f"{name} không có trong PATH.")
    return found


def write_progress(path: Path | None, stage: str, percent: float, message: str) -> None:
    if not path:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    value = 100.0 if stage == "completed" else max(0.0, min(99.5, percent))
    temp.write_text(json.dumps({
        "stage": stage, "progress": round(value, 1),
        "message": message, "updated_at": time.time()
    }, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def is_cancelled(cancel_path: Path | None) -> bool:
    return bool(cancel_path and cancel_path.exists())


def run_checked(
    command: list[str], log_path: Path, cancel_path: Path | None,
    progress_path: Path | None = None, stage: str = "", start_percent: float = 0,
    end_percent: float = 0, duration: float = 0, label: str = ""
) -> None:
    with log_path.open("a", encoding="utf-8", errors="replace") as log:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=log,
            text=True, encoding="utf-8", errors="replace", bufsize=1
        )
        assert process.stdout is not None
        for raw_line in process.stdout:
            if is_cancelled(cancel_path):
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                raise InterruptedError("Đã hủy theo yêu cầu.")
            line = raw_line.strip()
            if line.startswith("out_time_us=") and duration > 0:
                try:
                    current = max(0.0, int(line.split("=", 1)[1]) / 1_000_000)
                    ratio = min(1.0, current / duration)
                    percent = start_percent + (end_percent - start_percent) * ratio
                    write_progress(
                        progress_path, stage, percent,
                        f"{label}: {current:.1f}/{duration:.1f} giây."
                    )
                except ValueError:
                    pass
        return_code = process.wait()
        if return_code != 0:
            raise subprocess.CalledProcessError(return_code, command)
    if stage and end_percent:
        write_progress(progress_path, stage, end_percent, label + ": hoàn tất.")


def probe(ffprobe: str, source: Path) -> tuple[dict, float, float]:
    result = subprocess.run(
        [
            ffprobe, "-v", "error",
            "-show_entries",
            "stream=index,codec_type,width,height,avg_frame_rate,r_frame_rate,pix_fmt,color_range,color_space,color_transfer,color_primaries:stream_disposition=attached_pic:format=duration",
            "-of", "json", str(source)
        ],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    data = json.loads(result.stdout)
    streams = data.get("streams") or []
    video_streams = [
        item for item in streams
        if item.get("codec_type") == "video"
        and not (item.get("disposition") or {}).get("attached_pic")
    ]
    if not video_streams:
        raise RuntimeError("File không chứa video stream chính.")
    if len(video_streams) != 1:
        raise RuntimeError(
            f"AI Upscale hiện chỉ xử lý một video stream chính; nguồn có {len(video_streams)} stream. "
            "Không tự ý bỏ các góc máy/video track phụ."
        )
    stream = video_streams[0]

    def to_float(value: str) -> float:
        try:
            numerator, denominator = value.split("/", 1)
            denominator = float(denominator)
            return float(numerator) / denominator if denominator else 0.0
        except (ValueError, TypeError, ZeroDivisionError):
            return 0.0

    average = to_float(stream.get("avg_frame_rate", "0/0"))
    nominal = to_float(stream.get("r_frame_rate", "0/0"))
    if average <= 0 or nominal <= 0:
        raise RuntimeError(
            "FFprobe không xác định được cả FPS trung bình và FPS danh nghĩa. "
            "Dừng AI Upscale để tránh tự đoán thời lượng/đồng bộ."
        )
    fps = average
    pixel_format = str(stream.get("pix_fmt") or "").lower()
    high_bit_depth_markers = (
        "p9le", "p9be", "p10le", "p10be", "p12le", "p12be",
        "p14le", "p14be", "p16le", "p16be", "p010", "p012",
        "gray9", "gray10", "gray12", "gray14", "gray16",
        "rgb30", "bgr30", "x2rgb10", "x2bgr10",
        "rgb48", "bgr48", "rgba64", "bgra64", "f32", "f64", "xyz12"
    )
    if any(token in pixel_format for token in high_bit_depth_markers):
        raise RuntimeError(
            f"AI Upscale hiện chỉ nhận video SDR 8-bit; nguồn đang dùng {pixel_format}. "
            "Từ chối tự hạ bit-depth để tránh làm giảm chất lượng màu."
        )
    transfer = str(stream.get("color_transfer") or "").lower()
    if transfer in {"smpte2084", "arib-std-b67"}:
        raise RuntimeError(
            f"AI Upscale hiện chưa có pipeline HDR/tone-mapping an toàn ({transfer}). "
            "Hãy dùng nguồn SDR 8-bit; không tự chuyển HDR sang SDR."
        )
    if average and nominal and abs(average - nominal) / max(average, nominal) > 0.005:
        raise RuntimeError(
            "Phát hiện video có dấu hiệu VFR (Variable Frame Rate). "
            "Phiên bản này yêu cầu CFR để tránh lệch đồng bộ hình, tiếng và phụ đề."
        )
    duration = float((data.get("format") or {}).get("duration") or 0)
    width, height = int(stream.get("width") or 0), int(stream.get("height") or 0)
    if width <= 0 or height <= 0:
        raise RuntimeError("Không đọc được kích thước video.")
    return stream, fps, duration


def output_pixel_format(source_pixel_format: str) -> str:
    value = (source_pixel_format or "").lower()
    if value.startswith(("yuva", "gbrap", "rgba", "bgra", "argb", "abgr")):
        raise RuntimeError(
            f"AI Upscale hiện chưa hỗ trợ video có kênh alpha ({value}); "
            "từ chối tự xóa độ trong suốt."
        )
    if "422" in value:
        return "yuv422p"
    if "444" in value or value.startswith(("gbrp", "rgb", "bgr")):
        return "yuv444p"
    if value.startswith(("yuv420", "yuvj420", "nv12", "nv21")):
        return "yuv420p"
    if value == "gray":
        return "gray"
    raise RuntimeError(
        f"AI Upscale chưa có quy tắc giữ chroma an toàn cho pixel format {value or 'unknown'}."
    )


def verify_output(
    ffprobe: str, source: Path, output: Path,
    expected_width: int, expected_height: int
) -> None:
    def inspect(path: Path) -> list[dict]:
        result = subprocess.run(
            [
                ffprobe, "-v", "error",
                "-show_entries", "stream=codec_type,codec_name,width,height,color_range,color_space,color_primaries,color_transfer:stream_disposition=attached_pic",
                "-of", "json", str(path)
            ],
            check=True, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
        return json.loads(result.stdout).get("streams") or []

    source_streams = inspect(source)
    output_streams = inspect(output)
    video = next((
        item for item in output_streams
        if item.get("codec_type") == "video"
        and not (item.get("disposition") or {}).get("attached_pic")
    ), None)
    if not video:
        raise RuntimeError("Kiểm tra sau mã hóa: file đầu ra không có video stream.")
    if video.get("codec_name") != "hevc":
        raise RuntimeError(
            f"Kiểm tra sau mã hóa: video đầu ra phải là HEVC/H.265, "
            f"nhưng nhận được {video.get('codec_name') or 'không xác định'}."
        )
    actual = (int(video.get("width") or 0), int(video.get("height") or 0))
    expected = (expected_width, expected_height)
    if actual != expected:
        raise RuntimeError(
            f"Kích thước video đầu ra không đúng: nhận {actual[0]}x{actual[1]}, "
            f"yêu cầu {expected[0]}x{expected[1]}."
        )
    source_video = next((
        item for item in source_streams
        if item.get("codec_type") == "video"
        and not (item.get("disposition") or {}).get("attached_pic")
    ), None)
    if source_video:
        for key, label in (
            ("color_range", "dải màu"),
            ("color_space", "ma trận màu"),
            ("color_primaries", "color primaries"),
            ("color_transfer", "transfer"),
        ):
            expected_value = source_video.get(key)
            actual_value = video.get(key)
            if expected_value and expected_value not in {"unknown", "unspecified"}:
                if actual_value != expected_value:
                    raise RuntimeError(
                        f"Metadata {label} thay đổi: nguồn={expected_value}, đầu ra={actual_value}."
                    )

    for stream_type in ("audio", "subtitle", "attachment"):
        before = sum(1 for item in source_streams if item.get("codec_type") == stream_type)
        after = sum(1 for item in output_streams if item.get("codec_type") == stream_type)
        if before != after:
            raise RuntimeError(
                f"Kiểm tra sau mã hóa: số stream {stream_type} thay đổi "
                f"({before} nguồn → {after} đầu ra). Không đánh dấu file là hoàn tất."
            )


def run_upscale(args: argparse.Namespace) -> int:
    source = args.input.expanduser().resolve()
    output = args.output.expanduser().resolve()
    if not source.is_file():
        raise RuntimeError(f"Không tìm thấy video đầu vào: {source}")
    if source == output:
        raise RuntimeError("File đầu ra phải khác file đầu vào.")
    if args.model not in ALLOWED_MODELS:
        raise RuntimeError("Model không được hỗ trợ.")
    if args.scale not in {2, 3, 4}:
        raise RuntimeError("Scale chỉ nhận 2x, 3x hoặc 4x.")
    if args.tile not in {0, 32, 64, 128, 256, 512, 1024}:
        raise RuntimeError("Tile không hợp lệ.")
    if not 0 <= args.crf <= 51:
        raise RuntimeError("CRF phải nằm trong khoảng 0..51.")

    ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
    engine = Path(args.engine).expanduser().resolve() if args.engine else None
    if not engine or not engine.is_file():
        binary = shutil.which("realesrgan-ncnn-vulkan.exe") or shutil.which("realesrgan-ncnn-vulkan")
        engine = Path(binary).resolve() if binary else None
    if not engine or not engine.is_file():
        raise RuntimeError("Không tìm thấy realesrgan-ncnn-vulkan. Chạy install-ai-upscaler.bat.")
    model_dir = engine.parent / "models"
    if not model_dir.is_dir():
        raise RuntimeError(f"Thiếu thư mục model đi kèm Real-ESRGAN: {model_dir}")
    model_scale, model_stem = model_native_scale_and_stem(args.model, args.scale)
    model_param = model_dir / f"{model_stem}.param"
    model_bin = model_dir / f"{model_stem}.bin"
    if not model_param.is_file() or not model_bin.is_file():
        raise RuntimeError(
            f"Model {args.model} chưa được cài đầy đủ. Cần cả "
            f"{model_param.name} và {model_bin.name} trong {model_dir}."
        )

    stream, fps, duration = probe(ffprobe, source)
    source_width = int(stream["width"])
    source_height = int(stream["height"])
    if (
        source_width * model_scale > 16384
        or source_height * model_scale > 16384
    ):
        raise RuntimeError(
            f"Model AI xử lý nội bộ ở {model_scale}x; kích thước trung gian vượt "
            "giới hạn an toàn 16384 px trên một chiều."
        )
    final_pixel_format = output_pixel_format(str(stream.get("pix_fmt") or ""))

    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.stem + ".partial.mkv")
    partial.unlink(missing_ok=True)
    log_path = (
        args.log_file.expanduser().resolve()
        if args.log_file else output.with_name(output.stem + ".upscale.log")
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.unlink(missing_ok=True)
    progress, cancel = args.progress_file, args.cancel_file
    write_progress(progress, "prepare", 1, "Đang kiểm tra video, GPU và model…")
    print(f"Input: {stream['width']}x{stream['height']} @ {fps:.6g} fps, {duration:.1f}s")

    try:
        with tempfile.TemporaryDirectory(prefix="tsmz_ai_upscale_", dir=output.parent) as temp:
            temp_dir = Path(temp)
            frames_in, frames_out = temp_dir / "input_frames", temp_dir / "upscaled_frames"
            frames_in.mkdir()
            frames_out.mkdir()

            write_progress(progress, "extract", 4, "Đang giải mã và tách khung hình…")
            run_checked([
                ffmpeg, "-hide_banner", "-y", "-i", str(source),
                "-progress", "pipe:1", "-stats_period", "0.5", "-nostats",
                "-map", "0:V:0", "-fps_mode", "passthrough",
                str(frames_in / "%08d.png")
            ], log_path, cancel, progress, "extract", 4, 14, duration,
               "Đang tách khung hình")
            input_frame = next(frames_in.glob("*.png"), None)
            if input_frame is None:
                raise RuntimeError("Không tách được khung hình từ video.")
            total = sum(1 for _ in frames_in.glob("*.png"))
            frame_probe = subprocess.run(
                [
                    ffprobe, "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=width,height", "-of", "json", str(input_frame)
                ],
                check=True, capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            frame_streams = json.loads(frame_probe.stdout).get("streams") or []
            if not frame_streams:
                raise RuntimeError("Không đọc được kích thước frame sau khi áp dụng xoay video.")
            frame_width = int(frame_streams[0].get("width") or 0)
            frame_height = int(frame_streams[0].get("height") or 0)
            if (
                frame_width * model_scale > 16384
                or frame_height * model_scale > 16384
            ):
                raise RuntimeError(
                    f"Frame sau khi áp dụng góc xoay có kích thước AI nội bộ {model_scale}x "
                    "vượt giới hạn 16384 px trên một chiều."
                )
            output_width = frame_width * args.scale
            output_height = frame_height * args.scale
            resize_filter = final_resize_filter(
                frame_width, frame_height, args.scale, model_scale
            )
            print(f"Output: {output_width}x{output_height} · HEVC / MKV · {final_pixel_format}")

            write_progress(progress, "upscale", 15, f"Đã tách {total:,} khung hình. Bắt đầu AI Upscale…")
            command = [
                str(engine), "-i", str(frames_in), "-o", str(frames_out),
                "-m", str(model_dir), "-n", args.model,
                "-s", str(model_scale), "-t", str(args.tile), "-f", "png"
            ]
            if args.verbose_progress:
                command.append("-v")
            with log_path.open("a", encoding="utf-8", errors="replace") as log:
                process = subprocess.Popen(
                    command, cwd=str(engine.parent), stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                    errors="replace", bufsize=1
                )
                assert process.stdout is not None
                output_lines: queue.Queue[str | None] = queue.Queue()

                def read_engine_output() -> None:
                    try:
                        for line in process.stdout:
                            output_lines.put(line)
                    finally:
                        output_lines.put(None)

                reader = threading.Thread(target=read_engine_output, daemon=True)
                reader.start()
                done = 0
                reader_finished = False
                while process.poll() is None or not reader_finished or not output_lines.empty():
                    if is_cancelled(cancel) and process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=8)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
                    try:
                        line = output_lines.get(timeout=0.25)
                    except queue.Empty:
                        continue
                    if line is None:
                        reader_finished = True
                        continue
                    log.write(line)
                    log.flush()
                    if " -> " in line and line.rstrip().endswith(" done"):
                        done += 1
                        percent = 15 + 70 * min(1.0, done / total)
                        write_progress(
                            progress, "upscale", percent,
                            f"AI Upscale: {done:,}/{total:,} khung hình."
                        )
                return_code = process.wait()
                reader.join(timeout=2)
                if is_cancelled(cancel):
                    raise InterruptedError("Đã hủy AI Upscale.")
                if return_code != 0:
                    raise subprocess.CalledProcessError(return_code, command)

            done = sum(1 for _ in frames_out.glob("*.png"))
            if done != total:
                raise RuntimeError(
                    f"Engine xuất thiếu khung hình: {done:,}/{total:,}. "
                    "Không tạo file đầu ra chưa hoàn chỉnh."
                )

            write_progress(progress, "encode", 88, "Đang ghép video và mã hóa H.265…")
            encode = [
                ffmpeg, "-hide_banner", "-y", "-framerate", f"{fps:.12g}",
                "-i", str(frames_out / "%08d.png"), "-i", str(source),
                "-map", "0:v:0", "-map", "1:a?", "-map", "1:s?", "-map", "1:t?",
                "-map_metadata", "1", "-map_chapters", "1",
                "-metadata:s:v:0", "rotate=0",
                "-c:v", "libx265", "-preset", args.preset,
            ]
            if resize_filter:
                encode += ["-vf", resize_filter]
            for field, option in (
                ("color_range", "-color_range"),
                ("color_space", "-colorspace"),
                ("color_primaries", "-color_primaries"),
                ("color_transfer", "-color_trc"),
            ):
                value = str(stream.get(field) or "").lower()
                if value and value not in {"unknown", "unspecified"}:
                    encode += [option, value]
            if args.lossless:
                encode += ["-x265-params", "lossless=1"]
            else:
                encode += ["-crf", str(args.crf)]
            encode += [
                "-pix_fmt", final_pixel_format, "-c:a", "copy", "-c:s", "copy", "-c:t", "copy",
                "-fps_mode", "cfr", "-max_muxing_queue_size", "2048",
                "-progress", "pipe:1", "-stats_period", "0.5", "-nostats", str(partial)
            ]
            run_checked(
                encode, log_path, cancel, progress, "encode", 88, 99, duration,
                "Đang ghép video và mã hóa H.265"
            )
            if not partial.is_file() or partial.stat().st_size <= 0:
                raise RuntimeError("FFmpeg không tạo được file đầu ra hợp lệ.")
            write_progress(progress, "verify", 99, "Đang kiểm tra kích thước và các luồng âm thanh/phụ đề…")
            verify_output(ffprobe, source, partial, output_width, output_height)
            partial.replace(output)

        write_progress(progress, "completed", 100, "AI Upscale và mã hóa H.265 hoàn tất.")
        print(f"Finished: {output}")
        return 0
    except InterruptedError:
        partial.unlink(missing_ok=True)
        print("Cancelled", file=sys.stderr)
        return 130
    except Exception:
        partial.unlink(missing_ok=True)
        raise
    finally:
        if not args.keep_log and output.is_file():
            log_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Real-ESRGAN AI video upscaling + H.265/MKV muxing for TSMZ."
    )
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--engine", default="")
    parser.add_argument("--scale", type=int, choices=[2, 3, 4], default=4)
    parser.add_argument("--model", default="realesrgan-x4plus")
    parser.add_argument("--tile", type=int, choices=[0, 32, 64, 128, 256, 512, 1024], default=0)
    parser.add_argument("--crf", type=int, default=18)
    parser.add_argument("--preset", choices=["fast", "medium", "slow", "slower"], default="medium")
    parser.add_argument("--lossless", action="store_true")
    parser.add_argument("--progress-file", type=Path)
    parser.add_argument("--cancel-file", type=Path)
    parser.add_argument("--verbose-progress", action="store_true")
    parser.add_argument("--log-file", type=Path)
    parser.add_argument("--keep-log", action="store_true")
    args = parser.parse_args()
    try:
        return run_upscale(args)
    except subprocess.CalledProcessError as exc:
        print(f"External command failed with exit code {exc.returncode}.", file=sys.stderr)
        log_path = (
            args.log_file.expanduser().resolve()
            if args.log_file else args.output.expanduser().resolve().with_name(
                args.output.expanduser().resolve().stem + ".upscale.log"
            )
        )
        if log_path.is_file():
            try:
                print("--- External tool log (last 30 lines) ---", file=sys.stderr)
                print("\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]), file=sys.stderr)
            except OSError:
                pass
        return exc.returncode or 1
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        log_path = (
            args.log_file.expanduser().resolve()
            if args.log_file else args.output.expanduser().resolve().with_name(
                args.output.expanduser().resolve().stem + ".upscale.log"
            )
        )
        if log_path.is_file():
            try:
                print("--- External tool log (last 30 lines) ---", file=sys.stderr)
                print("\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]), file=sys.stderr)
            except OSError:
                pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
