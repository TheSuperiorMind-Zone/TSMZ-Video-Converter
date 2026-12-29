# © Copyright by The Superior Mind-Zone — TSMZ HTML interface contract tests.
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
SERVER = (ROOT / "server.py").read_text(encoding="utf-8")


class FrontendContractTests(unittest.TestCase):
    def test_copyright_notice_is_present_in_interface(self):
        self.assertIn('meta name="copyright" content="© Copyright by The Superior Mind-Zone"', HTML)
        self.assertIn("© Copyright by The Superior Mind-Zone", HTML)

    def test_server_reports_public_package_version(self):
        self.assertIn('server_version = "TSMZ-VideoConverter/0.4.5"', SERVER)
        self.assertIn('"app_version": "0.4.5"', SERVER)

    def test_compact_html_first_pc_workspace_is_present(self):
        self.assertIn("Compact HTML-first PC workspace", HTML)
        self.assertIn("HTML WORKSPACE · LOCAL PC", HTML)
        self.assertIn("desktop wrapper hoặc Electron", HTML)

    def test_both_processing_modes_are_available(self):
        self.assertIn('value="hevc"', HTML)
        self.assertIn('value="ai-upscale"', HTML)

    def test_ai_settings_are_wired_to_upload_request(self):
        for element_id in ("mode", "scale", "model", "tile"):
            self.assertIn(f'id="{element_id}"', HTML)
            self.assertIn(f"{element_id}: $('{element_id}').value", HTML)

    def test_progress_cancel_and_error_ui_are_present(self):
        for element_id in ("progressPanel", "progressBar", "cancel", "errorBox", "result"):
            self.assertIn(f'id="{element_id}"', HTML)
        self.assertIn("job.message ||", HTML)
        self.assertIn("formatTime(job.elapsed || 0)", HTML)
        self.assertIn("fetch('/api/cancel/' + currentJobId", HTML)
        self.assertIn('id="openLogs"', HTML)
        self.assertIn("fetch('/api/open-logs')", HTML)
        self.assertIn("job.log_files", HTML)

    def test_ai_limitations_are_visible(self):
        self.assertIn("aiModeWarning", HTML)
        self.assertIn("ranh giới tile", HTML)
        self.assertIn("GPU chưa kiểm tra", HTML)

    def test_inline_script_exists_and_is_extractable(self):
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", HTML, flags=re.I | re.S)
        self.assertEqual(len(scripts), 1)
        self.assertIn("async function checkEngine()", scripts[0])
        self.assertIn("async function pollJob()", scripts[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
