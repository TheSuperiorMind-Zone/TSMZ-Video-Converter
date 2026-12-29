# © Copyright by The Superior Mind-Zone — TSMZ conversion pipeline tests.
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT
sys.path.insert(0, str(APP))

import server
import upscale_video


def ffprobe_result(streams: list[dict], duration: float = 1.25) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(
        args=["ffprobe"], returncode=0,
        stdout=json.dumps({"streams": streams, "format": {"duration": str(duration)}}),
        stderr=""
    )


def video_stream(
    *, width: int = 320, height: int = 180, avg: str = "24/1",
    nominal: str = "24/1", pixel_format: str = "yuv420p",
    transfer: str = "bt709", attached_pic: int = 0
) -> dict:
    return {
        "index": 0, "codec_type": "video", "width": width, "height": height,
        "avg_frame_rate": avg, "r_frame_rate": nominal, "pix_fmt": pixel_format,
        "color_range": "tv", "color_space": "bt709",
        "color_transfer": transfer, "color_primaries": "bt709",
        "disposition": {"attached_pic": attached_pic}
    }


class PureFunctionTests(unittest.TestCase):
    def test_safe_filename_removes_path_and_unsafe_characters(self):
        name = server.safe_filename(r"..\..\private\film?.mkv")
        self.assertEqual(name, "film_.mkv")
        self.assertNotIn("/", name)
        self.assertNotIn("\\", name)

    def test_parse_out_time(self):
        self.assertAlmostEqual(server.parse_out_time("01:02:03.500"), 3723.5)
        self.assertIsNone(server.parse_out_time("not-a-time"))

    def test_json_bytes_preserves_unicode(self):
        payload = server.json_bytes({"message": "Đã hoàn tất"})
        self.assertIn("Đã hoàn tất".encode("utf-8"), payload)

    def test_append_diagnostic_creates_parent_and_appends(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "logs" / "job.log"
            server.append_diagnostic(path, "First failure")
            server.append_diagnostic(path, "Second failure")
            content = path.read_text(encoding="utf-8")
            self.assertIn("First failure", content)
            self.assertIn("Second failure", content)

    def test_pixel_format_mapping(self):
        cases = {
            "yuv420p": "yuv420p",
            "yuvj420p": "yuv420p",
            "nv12": "yuv420p",
            "yuv422p": "yuv422p",
            "yuvj422p": "yuv422p",
            "yuv444p": "yuv444p",
            "gbrp": "yuv444p",
            "gray": "gray",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(upscale_video.output_pixel_format(source), expected)

    def test_ai_final_resize_filter_matches_2x_3x_and_native_4x(self):
        self.assertEqual(
            upscale_video.final_resize_filter(320, 180, 2),
            "scale=640:360:flags=lanczos",
        )
        self.assertEqual(
            upscale_video.final_resize_filter(320, 180, 3),
            "scale=960:540:flags=lanczos",
        )
        self.assertIsNone(upscale_video.final_resize_filter(320, 180, 4))
        self.assertIsNone(upscale_video.final_resize_filter(320, 180, 2, native_scale=2))
        self.assertIsNone(upscale_video.final_resize_filter(320, 180, 3, native_scale=3))

    def test_ai_final_resize_filter_rejects_invalid_dimensions_and_scale(self):
        for args in ((0, 180, 2), (320, 0, 3), (320, 180, 1), (320, 180, 5)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    upscale_video.final_resize_filter(*args)

    def test_model_native_scale_and_file_stem(self):
        for requested in (2, 3, 4):
            with self.subTest(requested=requested):
                self.assertEqual(
                    upscale_video.model_native_scale_and_stem(
                        "realesr-animevideov3", requested
                    ),
                    (requested, f"realesr-animevideov3-x{requested}"),
                )
                self.assertEqual(
                    upscale_video.model_native_scale_and_stem(
                        "realesrgan-x4plus", requested
                    ),
                    (4, "realesrgan-x4plus"),
                )

    def test_model_native_scale_rejects_unknown_model(self):
        with self.assertRaises(ValueError):
            upscale_video.model_native_scale_and_stem("not-a-model", 4)

    def test_pixel_format_refuses_alpha_and_unknown_sampling(self):
        for source in ("yuva420p", "gbrap", "yuv410p", "unknown"):
            with self.subTest(source=source):
                with self.assertRaises(RuntimeError):
                    upscale_video.output_pixel_format(source)


class SubprocessControlTests(unittest.TestCase):
    def test_ffmpeg_progress_parser_updates_stage_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            progress = root / "progress.json"
            log = root / "process.log"
            command = [
                sys.executable, "-c",
                "print('out_time_us=500000', flush=True)"
            ]
            upscale_video.run_checked(
                command, log, None, progress, "encode", 10, 90, 1.0, "encode test"
            )
            state = json.loads(progress.read_text(encoding="utf-8"))
            self.assertEqual(state["stage"], "encode")
            self.assertEqual(state["progress"], 90.0)
            self.assertIn("hoàn tất", state["message"])

    def test_ffmpeg_progress_runner_cancels_on_cancel_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cancel = root / "cancel.flag"
            cancel.write_text("cancel", encoding="utf-8")
            command = [
                sys.executable, "-c",
                "import time; print('started', flush=True); time.sleep(10)"
            ]
            with self.assertRaises(InterruptedError):
                upscale_video.run_checked(command, root / "process.log", cancel)


class ProbeGuardTests(unittest.TestCase):
    def call_probe(self, stream: dict):
        with patch("upscale_video.subprocess.run", return_value=ffprobe_result([stream])):
            return upscale_video.probe("ffprobe", Path("input.mkv"))

    def test_probe_accepts_valid_sdr_and_uses_average_rate(self):
        stream = video_stream(avg="24000/1001", nominal="24/1")
        result, fps, duration = self.call_probe(stream)
        self.assertEqual(result["width"], 320)
        self.assertAlmostEqual(fps, 24000 / 1001, places=6)
        self.assertEqual(duration, 1.25)

    def test_probe_ignores_attached_cover_art(self):
        main = video_stream()
        cover = video_stream(width=600, height=600, attached_pic=1)
        with patch(
            "upscale_video.subprocess.run",
            return_value=ffprobe_result([cover, main])
        ):
            stream, fps, duration = upscale_video.probe("ffprobe", Path("input.mkv"))
        self.assertEqual((stream["width"], stream["height"]), (320, 180))

    def test_probe_rejects_multiple_primary_video_tracks(self):
        first = video_stream()
        second = video_stream(width=640, height=360)
        with patch(
            "upscale_video.subprocess.run",
            return_value=ffprobe_result([first, second])
        ):
            with self.assertRaisesRegex(RuntimeError, "video stream chính"):
                upscale_video.probe("ffprobe", Path("input.mkv"))

    def test_probe_rejects_high_bit_depth(self):
        with self.assertRaisesRegex(RuntimeError, "8-bit"):
            self.call_probe(video_stream(pixel_format="yuv420p10le"))

    def test_probe_rejects_9_bit_sources(self):
        with self.assertRaisesRegex(RuntimeError, "8-bit"):
            self.call_probe(video_stream(pixel_format="yuv420p9le"))

    def test_probe_rejects_hdr(self):
        with self.assertRaisesRegex(RuntimeError, "HDR"):
            self.call_probe(video_stream(transfer="smpte2084"))

    def test_probe_rejects_obvious_vfr_rate_mismatch(self):
        with self.assertRaisesRegex(RuntimeError, "VFR"):
            self.call_probe(video_stream(avg="25/1", nominal="50/1"))

    def test_probe_rejects_missing_rate(self):
        with self.assertRaisesRegex(RuntimeError, "FPS trung bình"):
            self.call_probe(video_stream(avg="0/0", nominal="0/0"))


class OutputVerificationTests(unittest.TestCase):
    def test_ai_output_verifier_accepts_matching_video_audio_subtitles_and_color(self):
        source_streams = [
            {
                "codec_type": "video", "codec_name": "h264", "width": 640, "height": 360,
                "color_range": "tv", "color_space": "bt709",
                "color_primaries": "bt709", "color_transfer": "bt709",
                "disposition": {"attached_pic": 0}
            },
            {"codec_type": "audio"},
            {"codec_type": "subtitle"},
            {"codec_type": "attachment"},
        ]
        output_streams = [
            dict(source_streams[0], codec_name="hevc", width=1280, height=720),
            {"codec_type": "audio"},
            {"codec_type": "subtitle"},
            {"codec_type": "attachment"},
        ]
        with patch(
            "upscale_video.subprocess.run",
            side_effect=[
                ffprobe_result(source_streams),
                ffprobe_result(output_streams),
            ],
        ):
            upscale_video.verify_output(
                "ffprobe", Path("input.mkv"), Path("output.mkv"), 1280, 720
            )

    def test_ai_output_verifier_rejects_non_hevc_output(self):
        source_streams = [
            dict(video_stream(), codec_name="h264", color_range="tv",
                 color_space="bt709", color_primaries="bt709", color_transfer="bt709")
        ]
        output_streams = [
            {"codec_type": "video", "codec_name": "h264", "width": 640, "height": 360,
             "color_range": "tv", "color_space": "bt709",
             "color_primaries": "bt709", "color_transfer": "bt709",
             "disposition": {"attached_pic": 0}}
        ]
        with patch(
            "upscale_video.subprocess.run",
            side_effect=[
                ffprobe_result(source_streams),
                ffprobe_result(output_streams),
            ],
        ):
            with self.assertRaisesRegex(RuntimeError, "HEVC/H.265"):
                upscale_video.verify_output(
                    "ffprobe", Path("input.mkv"), Path("output.mkv"), 640, 360
                )

    def test_ai_output_verifier_rejects_missing_subtitle(self):
        source_streams = [
            dict(video_stream(), color_range="tv", color_space="bt709",
                 color_primaries="bt709", color_transfer="bt709"),
            {"codec_type": "subtitle"},
        ]
        output_streams = [
            {"codec_type": "video", "codec_name": "hevc", "width": 640, "height": 360,
             "color_range": "tv", "color_space": "bt709",
             "color_primaries": "bt709", "color_transfer": "bt709",
             "disposition": {"attached_pic": 0}}
        ]
        with patch(
            "upscale_video.subprocess.run",
            side_effect=[
                ffprobe_result(source_streams),
                ffprobe_result(output_streams),
            ],
        ):
            with self.assertRaisesRegex(RuntimeError, "subtitle"):
                upscale_video.verify_output(
                    "ffprobe", Path("input.mkv"), Path("output.mkv"), 640, 360
                )

    def test_ai_output_verifier_rejects_wrong_dimensions(self):
        source_streams = [
            {"codec_type": "video", "width": 320, "height": 180,
             "color_range": "tv", "color_space": "bt709",
             "color_primaries": "bt709", "color_transfer": "bt709",
             "disposition": {"attached_pic": 0}}
        ]
        output_streams = [
            {"codec_type": "video", "codec_name": "hevc", "width": 640, "height": 360,
             "color_range": "tv", "color_space": "bt709",
             "color_primaries": "bt709", "color_transfer": "bt709",
             "disposition": {"attached_pic": 0}}
        ]
        with patch(
            "upscale_video.subprocess.run",
            side_effect=[
                ffprobe_result(source_streams),
                ffprobe_result(output_streams),
            ],
        ):
            with self.assertRaisesRegex(RuntimeError, "Kích thước"):
                upscale_video.verify_output(
                    "ffprobe", Path("input.mkv"), Path("output.mkv"), 1280, 720
                )

    def test_h265_postflight_checks_all_video_tracks(self):
        source_streams = [
            {"codec_type": "video", "codec_name": "mpeg4", "width": 320, "height": 180,
             "disposition": {"attached_pic": 0}},
            {"codec_type": "video", "codec_name": "mpeg4", "width": 640, "height": 360,
             "disposition": {"attached_pic": 0}},
            {"codec_type": "audio"}, {"codec_type": "subtitle"}, {"codec_type": "attachment"}
        ]
        output_streams = [
            {"codec_type": "video", "codec_name": "hevc", "width": 320, "height": 180,
             "disposition": {"attached_pic": 0}},
            {"codec_type": "video", "codec_name": "hevc", "width": 640, "height": 360,
             "disposition": {"attached_pic": 0}},
            {"codec_type": "audio"}, {"codec_type": "subtitle"}, {"codec_type": "attachment"}
        ]
        def fake_probe(command, timeout=12):
            data = source_streams if command[-1] == "input.mkv" else output_streams
            return subprocess.CompletedProcess(command, 0, json.dumps({"streams": data}), "")
        with patch("server.run_probe", side_effect=fake_probe):
            server.verify_h265_output("ffprobe", Path("input.mkv"), Path("output.mkv"))

    def test_h265_postflight_rejects_missing_attachment(self):
        source_streams = [
            {"codec_type": "video", "codec_name": "mpeg4", "width": 320, "height": 180,
             "disposition": {"attached_pic": 0}},
            {"codec_type": "attachment"}
        ]
        output_streams = [
            {"codec_type": "video", "codec_name": "hevc", "width": 320, "height": 180,
             "disposition": {"attached_pic": 0}}
        ]
        def fake_probe(command, timeout=12):
            data = source_streams if command[-1] == "input.mkv" else output_streams
            return subprocess.CompletedProcess(command, 0, json.dumps({"streams": data}), "")
        with patch("server.run_probe", side_effect=fake_probe):
            with self.assertRaisesRegex(RuntimeError, "attachment"):
                server.verify_h265_output("ffprobe", Path("input.mkv"), Path("output.mkv"))

    def test_h265_postflight_rejects_missing_video_track(self):
        source_streams = [
            {"codec_type": "video", "codec_name": "mpeg4", "width": 320, "height": 180,
             "disposition": {"attached_pic": 0}}
        ]
        output_streams = []
        def fake_probe(command, timeout=12):
            data = source_streams if command[-1] == "input.mkv" else output_streams
            return subprocess.CompletedProcess(command, 0, json.dumps({"streams": data}), "")
        with patch("server.run_probe", side_effect=fake_probe):
            with self.assertRaisesRegex(RuntimeError, "số video stream"):
                server.verify_h265_output("ffprobe", Path("input.mkv"), Path("output.mkv"))


class InstallerStatusTests(unittest.TestCase):
    def test_ai_status_requires_all_model_pairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = Path(tmp) / "realesrgan-ncnn-vulkan.exe"
            engine.write_bytes(b"test")
            models = Path(tmp) / "models"
            models.mkdir()
            names = (
                "realesrgan-x4plus",
                "realesrnet-x4plus",
                "realesrgan-x4plus-anime",
                "realesr-animevideov3-x2",
                "realesr-animevideov3-x3",
                "realesr-animevideov3-x4",
            )
            for name in names:
                (models / f"{name}.param").write_text("p", encoding="utf-8")
                (models / f"{name}.bin").write_bytes(b"b")
            with patch("server.find_ai_engine", return_value=str(engine)):
                self.assertTrue(server.ai_upscale_status()["ai_upscale_available"])
                (models / "realesrgan-x4plus-anime.bin").write_bytes(b"")
                empty_status = server.ai_upscale_status()
                self.assertFalse(empty_status["ai_upscale_available"])
                self.assertIn("realesrgan-x4plus-anime", empty_status["ai_upscale_missing_models"])
                (models / "realesrgan-x4plus-anime.bin").unlink()
                status = server.ai_upscale_status()
                self.assertIn("realesrgan-x4plus-anime", status["ai_upscale_missing_models"])
                (models / "realesrgan-x4plus-anime.bin").write_bytes(b"b")
                (models / "realesr-animevideov3-x3.param").unlink()
                anime_status = server.ai_upscale_status()
            self.assertFalse(status["ai_upscale_available"])
            self.assertFalse(anime_status["ai_upscale_available"])
            self.assertIn("realesr-animevideov3-x3", anime_status["ai_upscale_missing_models"])


class H265FailureCleanupTests(unittest.TestCase):
    def test_failed_encoder_removes_partial_output_and_keeps_diagnostic(self):
        class FailedProcess:
            stdout = ["out_time_us=500000\\n", "progress=end\\n"]

            def poll(self):
                return None

            def wait(self):
                return 1

            def terminate(self):
                return None

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work, logs = root / "work", root / "logs"
            work.mkdir()
            logs.mkdir()
            source, output = root / "input.mkv", root / "partial.mkv"
            source.write_bytes(b"input")
            output.write_bytes(b"incomplete output")
            job_id = "unittest-failed-encoder"
            with (
                patch.object(server, "WORK_DIR", work),
                patch.object(server, "LOG_DIR", logs),
                patch.object(server, "find_binary", side_effect=lambda name: name),
                patch.object(
                    server, "run_probe",
                    return_value=subprocess.CompletedProcess(
                        ["ffprobe"], 0, "1.0\\n", ""
                    ),
                ),
                patch.object(server.subprocess, "Popen", return_value=FailedProcess()),
                patch.dict(server.JOBS, {job_id: {"status": "queued"}}, clear=False),
            ):
                server.convert_worker(
                    job_id, source, output,
                    {"crf": 24, "preset": "fast", "lossless": False, "mode": "hevc"},
                )
                result = dict(server.JOBS[job_id])
                server.JOBS.pop(job_id, None)
            self.assertEqual(result.get("status"), "failed")
            self.assertFalse(output.exists())
            self.assertTrue(result.get("log_files"))
            diagnostic = logs / result["log_files"][0]
            self.assertIn("FFmpeg kết thúc với mã lỗi 1", diagnostic.read_text(encoding="utf-8"))


class H265IntegrationTests(unittest.TestCase):
    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"),
        "FFmpeg/FFprobe not installed in this environment",
    )
    def test_short_h265_conversion_preserves_audio_subtitle_and_attachment(self):
        status = server.ffmpeg_status()
        if not status.get("x265"):
            self.skipTest("This FFmpeg build does not include libx265")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "work"
            work.mkdir()
            subtitle = root / "sample.srt"
            subtitle.write_text(
                "1\n00:00:00,000 --> 00:00:00,800\nTSMZ test subtitle\n",
                encoding="utf-8"
            )
            attachment = root / "sample-font.txt"
            attachment.write_text("TSMZ attachment preservation test", encoding="utf-8")
            source = root / "source.mkv"
            output = root / "converted.mkv"
            create = [
                shutil.which("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "testsrc=size=160x90:rate=24",
                "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000",
                "-i", str(subtitle), "-t", "1.0",
                "-map", "0:v:0", "-map", "1:a:0", "-map", "2:s:0",
                "-c:v", "mpeg4", "-q:v", "5",
                "-c:a", "aac", "-c:s", "srt",
                "-shortest", "-attach", str(attachment),
                "-metadata:s:t", "mimetype=text/plain", str(source)
            ]
            subprocess.run(create, check=True, capture_output=True)
            job_id = "unittest-h265"
            logs = root / "logs"
            logs.mkdir()
            with patch.object(server, "WORK_DIR", work), patch.object(server, "LOG_DIR", logs):
                with patch.dict(server.JOBS, {job_id: {"status": "queued"}}, clear=False):
                    server.convert_worker(
                        job_id, source, output,
                        {"crf": 24, "preset": "fast", "lossless": False, "mode": "hevc"}
                    )
                    result = dict(server.JOBS[job_id])
                    server.JOBS.pop(job_id, None)
            self.assertEqual(result.get("status"), "completed", result.get("error"))
            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)
            probe = subprocess.run(
                [
                    shutil.which("ffprobe"), "-v", "error",
                    "-show_entries", "stream=codec_type,codec_name",
                    "-of", "json", str(output)
                ],
                check=True, capture_output=True, text=True
            )
            stream_types = [item["codec_type"] for item in json.loads(probe.stdout)["streams"]]
            self.assertIn("video", stream_types)
            self.assertIn("audio", stream_types)
            self.assertIn("subtitle", stream_types)
            self.assertIn("attachment", stream_types)


if __name__ == "__main__":
    unittest.main(verbosity=2)
