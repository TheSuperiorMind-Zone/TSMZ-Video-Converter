#!/usr/bin/env python3
"""Local PC backend for TSMZ Video Converter (H.265 stage).

© Copyright by The Superior Mind-Zone. Original TSMZ backend implementation.
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

BASE_DIR = Path(__file__).resolve().parent
WORK_DIR = BASE_DIR / "work"
OUTPUT_DIR = BASE_DIR / "output"
LOG_DIR = BASE_DIR / "logs"
HOST = "127.0.0.1"
PORT = 8765
CHUNK_SIZE = 1024 * 1024
MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024 * 1024  # 2 TiB safety ceiling
ALLOWED_EXTENSIONS = {
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".mts",
    ".m2ts", ".wmv", ".flv", ".mpg", ".mpeg", ".3gp", ".vob", ".ogv"
}
ALLOWED_PRESETS = {"fast", "medium", "slow", "slower"}
JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.RLock()

WORK_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)


def find_binary(name: str) -> str | None:
    return shutil.which(name) or shutil.which(name + ".exe")


def is_nonempty_file(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def run_probe(command: list[str], timeout: int = 12) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def ffmpeg_status() -> dict:
    ffmpeg = find_binary("ffmpeg")
    ffprobe = find_binary("ffprobe")
    if not ffmpeg:
        return {"available": False, "x265": False, "message": "Chưa tìm thấy FFmpeg trong PATH."}
    try:
        version = run_probe([ffmpeg, "-hide_banner", "-version"]).stdout.splitlines()[0]
        encoders = run_probe([ffmpeg, "-hide_banner", "-encoders"]).stdout
        has_x265 = bool(re.search(r"\blibx265\b", encoders))
        return {
            "available": True,
            "x265": has_x265,
            "ffprobe": bool(ffprobe),
            "version": version,
            "message": (
                "Sẵn sàng." if has_x265 and ffprobe else
                "Thiếu FFprobe trong PATH." if not ffprobe else
                "FFmpeg có mặt nhưng thiếu encoder libx265. Cần bản build có --enable-libx265."
            ),
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "x265": False, "message": f"Không kiểm tra được FFmpeg: {exc}"}


def json_bytes(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


def safe_filename(name: str) -> str:
    name = Path(name.replace("\\", "/")).name
    name = re.sub(r"[^\w .()\-\[\]]+", "_", name, flags=re.UNICODE).strip(" .")
    return name[:180] or "video"


def parse_out_time(value: str) -> float | None:
    try:
        hours, minutes, seconds = value.split(":")
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    except (ValueError, TypeError):
        return None


def update_job(job_id: str, **values) -> None:
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(values)


def append_diagnostic(log_path: Path, message: str) -> None:
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8", errors="replace") as log_file:
            log_file.write("\n" + message.rstrip() + "\n")
    except OSError:
        pass


def find_ai_engine() -> str | None:
    candidates = [
        BASE_DIR / "tools" / "realesrgan" / "realesrgan-ncnn-vulkan.exe",
        BASE_DIR / "tools" / "realesrgan" / "realesrgan-ncnn-vulkan",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate.resolve())
    return shutil.which("realesrgan-ncnn-vulkan.exe") or shutil.which("realesrgan-ncnn-vulkan")


def ai_upscale_status() -> dict:
    engine = find_ai_engine()
    model_dir = Path(engine).parent / "models" if engine else None
    required_models = (
        "realesrgan-x4plus",
        "realesrnet-x4plus",
        "realesrgan-x4plus-anime",
        "realesr-animevideov3-x2",
        "realesr-animevideov3-x3",
        "realesr-animevideov3-x4",
    )
    missing = []
    try:
        if not engine or not is_nonempty_file(Path(engine)) or not model_dir or not model_dir.is_dir():
            missing = list(required_models)
        else:
            for model in required_models:
                if (
                    not is_nonempty_file(model_dir / f"{model}.param")
                    or not is_nonempty_file(model_dir / f"{model}.bin")
                ):
                    missing.append(model)
    except OSError:
        missing = list(required_models)
    ready = bool(engine and not missing)
    message = (
        "Đã cài executable và đủ bốn model; Vulkan/GPU sẽ được kiểm tra khi chạy tác vụ."
        if ready else
        "Bộ Real-ESRGAN chưa đầy đủ. Chạy lại install-ai-upscaler.bat; thiếu model: "
        + ", ".join(missing)
    )
    return {
        "ai_upscale_available": ready,
        "ai_upscale_engine": engine or "",
        "ai_upscale_missing_models": missing,
        "ai_upscale_message": message,
    }


def verify_h265_output(ffprobe: str, source: Path, output: Path) -> None:
    def inspect(path: Path) -> list[dict]:
        result = run_probe([
            ffprobe, "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,width,height:stream_disposition=attached_pic",
            "-of", "json", str(path)
        ], timeout=45)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or f"FFprobe không đọc được {path.name}.")
        return json.loads(result.stdout).get("streams") or []

    before = inspect(source)
    after = inspect(output)
    source_videos = [
        item for item in before
        if item.get("codec_type") == "video"
        and not (item.get("disposition") or {}).get("attached_pic")
    ]
    output_videos = [
        item for item in after
        if item.get("codec_type") == "video"
        and not (item.get("disposition") or {}).get("attached_pic")
    ]
    if not source_videos or len(source_videos) != len(output_videos):
        raise RuntimeError(
            f"Hậu kiểm H.265 thất bại: số video stream thay đổi "
            f"({len(source_videos)} nguồn → {len(output_videos)} đầu ra)."
        )
    for index, (source_video, output_video) in enumerate(zip(source_videos, output_videos), 1):
        if output_video.get("codec_name") != "hevc":
            raise RuntimeError(f"Hậu kiểm H.265 thất bại: video stream {index} không phải HEVC.")
        if (
            source_video.get("width") != output_video.get("width")
            or source_video.get("height") != output_video.get("height")
        ):
            raise RuntimeError(
                f"Hậu kiểm H.265 thất bại: độ phân giải video stream {index} bị thay đổi ngoài dự kiến."
            )
    for stream_type in ("audio", "subtitle", "attachment"):
        expected = sum(1 for item in before if item.get("codec_type") == stream_type)
        actual = sum(1 for item in after if item.get("codec_type") == stream_type)
        if expected != actual:
            raise RuntimeError(
                f"Hậu kiểm H.265 thất bại: số luồng {stream_type} thay đổi "
                f"({expected} nguồn → {actual} đầu ra)."
            )


def ai_upscale_worker(job_id: str, input_path: Path, output_path: Path, settings: dict) -> None:
    progress_path = WORK_DIR / f"{job_id}.progress.json"
    cancel_path = WORK_DIR / f"{job_id}.cancel"
    log_path = LOG_DIR / f"{job_id}_ai.log"
    engine_log_path = LOG_DIR / f"{job_id}_upscale.log"
    start = time.time()
    try:
        status = ai_upscale_status()
        if not status["ai_upscale_available"]:
            raise RuntimeError(status["ai_upscale_message"])
        script = BASE_DIR / "upscale_video.py"
        if not script.is_file():
            raise RuntimeError("Thiếu upscale_video.py trong thư mục ứng dụng.")
        command = [
            sys.executable, str(script), str(input_path), str(output_path),
            "--engine", status["ai_upscale_engine"],
            "--scale", str(settings["scale"]), "--model", settings["model"],
            "--tile", str(settings["tile"]), "--crf", str(settings["crf"]),
            "--preset", settings["preset"],
            "--progress-file", str(progress_path), "--cancel-file", str(cancel_path),
            "--log-file", str(engine_log_path), "--verbose-progress",
        ]
        if settings.get("lossless"):
            command.append("--lossless")
        with log_path.open("w", encoding="utf-8", errors="replace") as log_file:
            process = subprocess.Popen(
                command, cwd=str(BASE_DIR), stdout=log_file, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace"
            )
            update_job(
                job_id, status="running", progress=0, stage="prepare",
                message="Chuẩn bị AI Upscale…", elapsed=0,
                command_summary="Real-ESRGAN NCNN/Vulkan + FFmpeg/libx265",
                process=process
            )
            while process.poll() is None:
                with JOBS_LOCK:
                    cancelled = JOBS.get(job_id, {}).get("cancel_requested", False)
                if cancelled and not cancel_path.exists():
                    cancel_path.write_text("cancel", encoding="utf-8")
                try:
                    if progress_path.is_file():
                        data = json.loads(progress_path.read_text(encoding="utf-8"))
                        update_job(
                            job_id, stage=data.get("stage", "running"),
                            progress=float(data.get("progress", 0)),
                            message=data.get("message", "Đang xử lý AI…"),
                            elapsed=time.time() - start
                        )
                except (OSError, ValueError, TypeError):
                    pass
                time.sleep(0.4)
            return_code = process.wait()
        with JOBS_LOCK:
            cancelled = JOBS.get(job_id, {}).get("cancel_requested", False)
        if cancelled or return_code == 130:
            output_path.unlink(missing_ok=True)
            output_path.with_name(output_path.stem + ".partial.mkv").unlink(missing_ok=True)
            update_job(job_id, status="cancelled", progress=0, error="Đã hủy theo yêu cầu.", process=None)
        elif return_code == 0 and output_path.is_file() and output_path.stat().st_size > 0:
            output_size = output_path.stat().st_size
            input_size = input_path.stat().st_size
            update_job(
                job_id, status="completed", progress=100,
                output_size=output_size, input_size=input_size,
                output_name=output_path.name,
                saved_percent=(1 - output_size / input_size) * 100 if input_size else 0,
                elapsed=time.time() - start, stage="completed",
                message="AI Upscale và mã hóa H.265 hoàn tất.", process=None
            )
        else:
            try:
                tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-24:]
                error = "\n".join(tail) or f"AI Upscale kết thúc với mã lỗi {return_code}."
            except OSError:
                error = f"AI Upscale kết thúc với mã lỗi {return_code}."
            append_diagnostic(log_path, "Kết quả tác vụ: thất bại.\n" + error)
            output_path.with_name(output_path.stem + ".partial.mkv").unlink(missing_ok=True)
            update_job(job_id, status="failed", error=error, process=None)
    except Exception as exc:
        append_diagnostic(log_path, "Kết quả tác vụ: thất bại.\n" + str(exc))
        output_path.unlink(missing_ok=True)
        output_path.with_name(output_path.stem + ".partial.mkv").unlink(missing_ok=True)
        update_job(job_id, status="failed", error=str(exc), process=None)
    finally:
        input_path.unlink(missing_ok=True)
        progress_path.unlink(missing_ok=True)
        cancel_path.unlink(missing_ok=True)
        with JOBS_LOCK:
            final_status = JOBS.get(job_id, {}).get("status")
        if final_status in {"completed", "cancelled"}:
            log_path.unlink(missing_ok=True)
            engine_log_path.unlink(missing_ok=True)
        else:
            retained = [item.name for item in (log_path, engine_log_path) if is_nonempty_file(item)]
            if retained:
                update_job(job_id, log_files=retained)


def convert_worker(job_id: str, input_path: Path, output_path: Path, settings: dict) -> None:
    if settings.get("mode") == "ai-upscale":
        ai_upscale_worker(job_id, input_path, output_path, settings)
        return
    ffmpeg = find_binary("ffmpeg")
    ffprobe = find_binary("ffprobe")
    if not ffmpeg or not ffprobe:
        input_path.unlink(missing_ok=True)
        update_job(job_id, status="failed", error="Cần cài cả FFmpeg và FFprobe, đồng thời thêm vào PATH.")
        return

    duration = 0.0
    try:
        probe = run_probe([
            ffprobe, "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(input_path)
        ], timeout=30)
        if probe.returncode == 0:
            duration = float(probe.stdout.strip().splitlines()[0])
    except (ValueError, IndexError, OSError, subprocess.SubprocessError):
        duration = 0.0

    command = [
        ffmpeg, "-hide_banner", "-y", "-noautorotate", "-i", str(input_path),
        "-map", "0:V?", "-map", "0:a?", "-map", "0:s?", "-map", "0:t?",
        "-map_metadata", "0", "-map_chapters", "0",
        "-c:v", "libx265", "-preset", settings["preset"],
    ]
    if settings["lossless"]:
        command += ["-x265-params", "lossless=1"]
    else:
        command += ["-crf", str(settings["crf"])]
    command += [
        "-c:a", "copy", "-c:s", "copy", "-c:t", "copy", "-fps_mode", "passthrough",
        "-max_muxing_queue_size", "2048", "-progress", "pipe:1",
        "-stats_period", "0.5", "-nostats", "-loglevel", "error", str(output_path)
    ]

    log_path = LOG_DIR / f"{job_id}_h265.log"
    start = time.time()
    try:
        with log_path.open("w", encoding="utf-8", errors="replace") as log_file:
            process = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=log_file,
                text=True, encoding="utf-8", errors="replace", bufsize=1
            )
            update_job(job_id, status="running", duration=duration, command_summary="FFmpeg + libx265", process=process)
            current_seconds = 0.0
            assert process.stdout is not None
            for raw_line in process.stdout:
                line = raw_line.strip()
                if "=" not in line:
                    continue
                key, value = line.split("=", 1)
                if key == "out_time":
                    parsed = parse_out_time(value)
                    if parsed is not None:
                        current_seconds = parsed
                elif key == "out_time_us":
                    try:
                        current_seconds = int(value) / 1_000_000
                    except ValueError:
                        pass
                elif key == "progress":
                    with JOBS_LOCK:
                        job = JOBS.get(job_id, {})
                        cancelled = job.get("cancel_requested", False)
                    if cancelled and process.poll() is None:
                        process.terminate()
                    elapsed = max(0.001, time.time() - start)
                    percent = min(99.5, current_seconds / duration * 100) if duration > 0 else None
                    update_job(job_id, progress=percent, elapsed=elapsed, encoded_seconds=current_seconds)
            return_code = process.wait()

        with JOBS_LOCK:
            cancelled = JOBS.get(job_id, {}).get("cancel_requested", False)
        if cancelled:
            try:
                output_path.unlink(missing_ok=True)
            except OSError:
                pass
            update_job(job_id, status="cancelled", progress=0, error="Đã hủy theo yêu cầu.", process=None)
        elif return_code == 0 and output_path.exists() and output_path.stat().st_size > 0:
            verify_h265_output(ffprobe, input_path, output_path)
            out_size = output_path.stat().st_size
            in_size = input_path.stat().st_size
            update_job(
                job_id, status="completed", progress=100, output_size=out_size,
                input_size=in_size, output_name=output_path.name,
                saved_percent=(1 - out_size / in_size) * 100 if in_size else 0,
                elapsed=time.time() - start, process=None
            )
        else:
            try:
                tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-18:]
                error = "\n".join(tail) or f"FFmpeg kết thúc với mã lỗi {return_code}."
            except OSError:
                error = f"FFmpeg kết thúc với mã lỗi {return_code}."
            append_diagnostic(log_path, "Kết quả tác vụ: thất bại.\n" + error)
            output_path.unlink(missing_ok=True)
            update_job(job_id, status="failed", error=error, process=None)
    except Exception as exc:  # keep the UI informed if the worker fails
        append_diagnostic(log_path, "Kết quả tác vụ: thất bại.\n" + str(exc))
        output_path.unlink(missing_ok=True)
        update_job(job_id, status="failed", error=str(exc), process=None)
    finally:
        # Keep diagnostics only for failed jobs; uploaded working copies are always temporary.
        input_path.unlink(missing_ok=True)
        with JOBS_LOCK:
            final_status = JOBS.get(job_id, {}).get("status")
        if final_status in {"completed", "cancelled"}:
            log_path.unlink(missing_ok=True)
        elif is_nonempty_file(log_path):
            update_job(job_id, log_files=[log_path.name])


class Handler(BaseHTTPRequestHandler):
    server_version = "TSMZ-VideoConverter/0.4.5"

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def send_json(self, status: int, data: dict):
        body = json_bytes(data)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/status":
            status = ffmpeg_status()
            status.update(ai_upscale_status())
            status.update({"output_dir": str(OUTPUT_DIR), "app_version": "0.4.5"})
            return self.send_json(200, status)
        if path.startswith("/api/jobs/"):
            job_id = path.rsplit("/", 1)[-1]
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if not job:
                    return self.send_json(404, {"error": "Không tìm thấy tác vụ."})
                safe = {k: v for k, v in job.items() if k not in {"process", "input_path", "output_path", "cancel_requested"}}
                if job.get("status") == "completed":
                    safe["download_url"] = f"/api/download/{job_id}"
            return self.send_json(200, safe)
        if path.startswith("/api/download/"):
            job_id = path.rsplit("/", 1)[-1]
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                output_path = job.get("output_path") if job and job.get("status") == "completed" else None
                output_name = job.get("output_name", "converted_H265.mkv") if job else "converted_H265.mkv"
            if not output_path or not Path(output_path).is_file():
                return self.send_json(404, {"error": "File đầu ra không tồn tại."})
            file_path = Path(output_path)
            self.send_response(200)
            self.send_header("Content-Type", "video/x-matroska")
            self.send_header("Content-Length", str(file_path.stat().st_size))
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(output_name)}")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                with file_path.open("rb") as stream:
                    shutil.copyfileobj(stream, self.wfile, length=CHUNK_SIZE)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        if path == "/api/open-output":
            try:
                if hasattr(os, "startfile"):
                    os.startfile(str(OUTPUT_DIR))  # type: ignore[attr-defined]
                else:
                    webbrowser.open(OUTPUT_DIR.as_uri())
                return self.send_json(200, {"ok": True})
            except Exception as exc:
                return self.send_json(500, {"error": str(exc)})
        if path == "/api/open-logs":
            try:
                if hasattr(os, "startfile"):
                    os.startfile(str(LOG_DIR))  # type: ignore[attr-defined]
                else:
                    webbrowser.open(LOG_DIR.as_uri())
                return self.send_json(200, {"ok": True})
            except Exception as exc:
                return self.send_json(500, {"error": str(exc)})
        if path in ("/", "/index.html"):
            file_path = BASE_DIR / "index.html"
            body = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        return self.send_json(404, {"error": "Không tìm thấy đường dẫn."})

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{HOST}:{PORT}":
            return self.send_json(403, {"error": "Từ chối yêu cầu khác nguồn."})
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/cancel/"):
            job_id = parsed.path.rsplit("/", 1)[-1]
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if not job:
                    return self.send_json(404, {"error": "Không tìm thấy tác vụ."})
                job["cancel_requested"] = True
                process = job.get("process")
                mode = (job.get("settings") or {}).get("mode", "hevc")
            if mode == "ai-upscale":
                (WORK_DIR / f"{job_id}.cancel").write_text("cancel", encoding="utf-8")
            elif process and process.poll() is None:
                try:
                    process.terminate()
                except OSError:
                    pass
            return self.send_json(200, {"ok": True})

        if parsed.path != "/api/convert":
            return self.send_json(404, {"error": "Không tìm thấy API."})

        query = parse_qs(parsed.query)
        mode = query.get("mode", ["hevc"])[0]
        if mode not in {"hevc", "ai-upscale"}:
            return self.send_json(400, {"error": "Chế độ xử lý không hợp lệ."})
        status = ffmpeg_status()
        if not status.get("x265") or not status.get("ffprobe"):
            return self.send_json(503, {"error": status.get("message", "Cần FFmpeg, FFprobe và libx265.")})
        if mode == "ai-upscale" and not ai_upscale_status().get("ai_upscale_available"):
            return self.send_json(503, {"error": ai_upscale_status()["ai_upscale_message"]})

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length <= 0 or content_length > MAX_UPLOAD_BYTES:
            return self.send_json(413, {"error": "Dung lượng file không hợp lệ hoặc vượt giới hạn an toàn 2 TiB."})

        original_name = safe_filename(query.get("filename", ["video"])[0])
        extension = Path(original_name).suffix.lower()
        if extension not in ALLOWED_EXTENSIONS:
            return self.send_json(415, {"error": "Định dạng video đầu vào chưa được cho phép trong bản đầu tiên."})
        try:
            crf = int(query.get("crf", ["18"])[0])
        except ValueError:
            crf = 18
        crf = max(14, min(24, crf))
        preset = query.get("preset", ["medium"])[0]
        if preset not in ALLOWED_PRESETS:
            preset = "medium"
        lossless = query.get("lossless", ["0"])[0] == "1"
        try:
            scale = int(query.get("scale", ["4"])[0])
            tile = int(query.get("tile", ["0"])[0])
        except ValueError:
            return self.send_json(400, {"error": "Scale hoặc tile không hợp lệ."})
        if scale not in {2, 3, 4} or tile not in {0, 32, 64, 128, 256, 512, 1024}:
            return self.send_json(400, {"error": "Scale chỉ nhận 2x/3x/4x; tile nhận Auto/32/64/128/256/512/1024."})
        model = query.get("model", ["realesrgan-x4plus"])[0]
        if model not in {"realesrgan-x4plus", "realesrnet-x4plus", "realesrgan-x4plus-anime", "realesr-animevideov3"}:
            return self.send_json(400, {"error": "Model Real-ESRGAN không hợp lệ."})

        job_id = uuid.uuid4().hex[:12]
        input_path = WORK_DIR / f"{job_id}_input{extension}"
        output_stem = Path(original_name).stem[:130] or "video"
        output_suffix = f"_AI{scale}x" if mode == "ai-upscale" else "_H265"
        output_path = OUTPUT_DIR / f"{output_stem}{output_suffix}_{job_id[:6]}.mkv"
        update = {
            "id": job_id, "status": "uploading", "progress": 0,
            "original_name": original_name, "input_path": str(input_path),
            "output_path": str(output_path), "input_size": content_length,
            "settings": {
                "codec": "H.265 / HEVC", "crf": crf, "preset": preset,
                "lossless": lossless, "container": "MKV", "mode": mode,
                "scale": scale, "model": model, "tile": tile
            },
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "cancel_requested": False,
        }
        with JOBS_LOCK:
            active = any(j.get("status") in {"uploading", "queued", "running"} for j in JOBS.values())
            if active:
                return self.send_json(409, {"error": "Đang có một tác vụ chuyển mã. Hãy chờ hoặc hủy tác vụ hiện tại trước."})
            JOBS[job_id] = update

        try:
            remaining = content_length
            with input_path.open("wb") as output:
                while remaining > 0:
                    chunk = self.rfile.read(min(CHUNK_SIZE, remaining))
                    if not chunk:
                        raise ConnectionError("Kết nối bị ngắt trong khi tải video lên.")
                    output.write(chunk)
                    remaining -= len(chunk)
            if input_path.stat().st_size != content_length:
                raise IOError("Kích thước file tải lên không khớp.")
        except Exception as exc:
            input_path.unlink(missing_ok=True)
            update_job(job_id, status="failed", error=str(exc))
            return self.send_json(400, {"error": f"Không nhận đủ file: {exc}"})

        update_job(job_id, status="queued")
        settings = {
            "crf": crf, "preset": preset, "lossless": lossless,
            "mode": mode, "scale": scale, "model": model, "tile": tile
        }
        threading.Thread(target=convert_worker, args=(job_id, input_path, output_path, settings), daemon=True).start()
        return self.send_json(202, {"job_id": job_id, "status": "queued"})


def main():
    print("=" * 58)
    print("TSMZ Video Converter — H.265 + AI Upscale — PC 0.4.0")
    print(f"Local address: http://{HOST}:{PORT}")
    print(f"Output folder: {OUTPUT_DIR}")
    print("Keep this window open while the converter is running.")
    print("=" * 58)
    try:
        httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as exc:
        print(f"Không thể mở cổng {PORT}: {exc}")
        input("Nhấn Enter để thoát...")
        return
    threading.Timer(1.0, lambda: webbrowser.open_new_tab(f"http://{HOST}:{PORT}")).start()
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("Đang tắt máy chủ...")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
