# © Copyright by The Superior Mind-Zone — TSMZ installer contract tests.
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AllInOneInstallerContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.installer = (ROOT / "install-all.bat").read_text(encoding="utf-8")
        cls.prerequisites = (ROOT / "install-prerequisites.ps1").read_text(encoding="utf-8")
        cls.ai_installer = (ROOT / "install-ai-upscaler.ps1").read_text(encoding="utf-8")
        cls.startup = (ROOT / "start-windows.bat").read_text(encoding="utf-8")
        cls.test_runner = (ROOT / "run-tests-windows.bat").read_text(encoding="utf-8")

    def test_installer_does_not_require_winget(self):
        self.assertNotIn("winget install", self.installer.lower())
        self.assertIn("install-prerequisites.ps1", self.installer)
        self.assertIn("-Component Python", self.installer)
        self.assertIn("-Component FFmpeg", self.installer)
        self.assertIn("python.org/ftp/python", self.prerequisites)
        self.assertIn("ffmpeg-release-essentials.zip", self.prerequisites)

    def test_python_download_is_installed_per_user_and_verified(self):
        self.assertIn("InstallAllUsers=0", self.prerequisites)
        self.assertIn("Include_launcher=1", self.prerequisites)
        self.assertIn("WaitForExit(600000)", self.prerequisites)
        self.assertIn("Python313", self.startup)

    def test_installer_skips_existing_complete_components(self):
        self.assertIn("[SKIP] Compatible Python is already installed.", self.installer)
        self.assertIn("[SKIP] FFmpeg, FFprobe and libx265 are already ready.", self.installer)
        self.assertIn("[SKIP] Real-ESRGAN executable and all six model pairs (12 files) are already installed.", self.installer)

    def test_ffmpeg_check_requires_ffprobe_and_libx265(self):
        self.assertIn("where ffmpeg", self.installer)
        self.assertIn("where ffprobe", self.installer)
        self.assertIn('findstr /i /c:"libx265"', self.installer)
        self.assertIn("libx265", self.prerequisites)

    def test_ai_install_has_timeout_progress_and_all_model_checks(self):
        self.assertIn("--max-time 1800", self.ai_installer)
        self.assertIn("--progress-bar", self.ai_installer)
        self.assertIn("Expand-Archive", self.ai_installer)
        self.assertIn("[1/5]", self.ai_installer)
        for model in (
            "realesrgan-x4plus",
            "realesrnet-x4plus",
            "realesrgan-x4plus-anime",
            "realesr-animevideov3-x2",
            "realesr-animevideov3-x3",
            "realesr-animevideov3-x4",
        ):
            self.assertIn(model, self.installer)
            self.assertIn(model, self.ai_installer)

    def test_tests_must_pass_before_converter_is_started(self):
        test_call = self.installer.index('call "%~dp0run-tests-windows.bat"')
        app_start = self.installer.index('start "TSMZ Video Converter"')
        failure_check = self.installer.index('if not "!TEST_EXIT!"=="0"')
        self.assertLess(test_call, failure_check)
        self.assertLess(failure_check, app_start)

    def test_python_launchers_use_default_python_three(self):
        self.assertIn("py -3 server.py", self.startup)
        self.assertIn("py -3 -m unittest discover", self.test_runner)
        self.assertNotIn("py -3.10", self.startup)
        self.assertNotIn("py -3.10", self.test_runner)

    def test_startup_finds_app_folder_when_hotfix_is_in_downloads(self):
        self.assertIn('set "APP_DIR=%~dp0"', self.startup)
        self.assertIn('for /r "%~dp0" %%F in (server.py)', self.startup)
        self.assertIn('if exist "%%~dpFindex.html"', self.startup)
        self.assertIn("Could not find server.py and index.html", self.startup)
        self.assertIn("beside server.py and index.html", self.startup)

    def test_startup_keeps_console_open_and_reports_server_exit_code(self):
        self.assertIn('set "APP_EXIT=!ERRORLEVEL!"', self.startup)
        self.assertIn("The server process exited with code", self.startup)
        self.assertIn("pause", self.startup)
        self.assertIn("goto :server_stopped", self.startup)


if __name__ == "__main__":
    unittest.main(verbosity=2)
