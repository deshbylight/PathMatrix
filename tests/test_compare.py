"""Comparison checks use real saved reports and controlled one-variable changes."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pathmatrix.compare import compare_files


CASES = Path(__file__).resolve().parents[1] / "docs" / "cases"
TAR = CASES / "windows-tar-0.1.0a1.json"
FFMPEG = CASES / "windows-ffmpeg-0.1.0a1.json"


class CompareTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name) / "PRIVATE-name.json"
        self.report = json.loads(TAR.read_text(encoding="utf-8"))

    def check(self, before, after, code):
        capture = StringIO()
        with redirect_stdout(capture), redirect_stderr(capture):
            self.assertEqual(compare_files(before, after), code, capture.getvalue())
        self.assertNotIn("PRIVATE", capture.getvalue())
        return capture.getvalue()

    def save(self, data):
        self.output.write_text(json.dumps(data), encoding="utf-8")
        return self.output

    def test_existing_failures_can_match(self):
        for path, count in ((TAR, 28), (FFMPEG, 48)):
            text = self.check(path, path, 0)
            self.assertIn(f"Compared: {count}, changed: 0", text)
        self.check(TAR, FFMPEG, 2)

    def test_reordering_duration_and_metadata(self):
        self.report["results"].reverse()
        self.report["results"][0]["duration_ms"] += 100
        self.report["environment"].update(
            python="3.13.2", python_bits=32, system_ansi_code_page=65001,
            process_ansi_code_page=1252, other="PRIVATE"
        )
        self.report["program_versions"]["tar"] = "PRIVATE"
        self.report["pathmatrix_version"] = "0.1.0a2"
        text = self.check(TAR, self.save(self.report), 0)
        for token in ("python", "python_bits", "1251 -> 65001", "program_versions", "pathmatrix_version"):
            self.assertIn(token, text)

    def test_fix_and_regression(self):
        for r in self.report["results"]:
            if r["case_id"] == "tar-output-accent":
                r.update(actual_file=r["expected_file"], exact_name=True, status="PASS", reason="ok")
        self.report["summary"].update(PASS=22, FAIL=6)
        new = self.save(self.report)
        self.assertIn("FAIL -> PASS: 2", self.check(TAR, new, 1))
        self.assertIn("PASS -> FAIL: 2", self.check(new, TAR, 1))

    def test_failure_changed_without_status_change(self):
        for row in self.report["results"]:
            if row["reason"] == "wrong_name":
                row["actual_file"] = "PRIVATE-new-name.tar"
        text = self.check(TAR, self.save(self.report), 1)
        self.assertIn("changed: 4", text)
        self.assertIn("actual_file", text)

    def test_missing_extra_duplicate_or_no_control(self):
        for change in ("control", "repeat", "duplicate", "subset"):
            with self.subTest(change=change):
                data = deepcopy(self.report)
                rows = data["results"]
                if change == "control":
                    rows[:] = [r for r in rows if r["case_id"] != "tar-output-ascii"]
                elif change == "repeat":
                    rows.pop()
                elif change == "duplicate":
                    rows.append(rows[0])
                else:
                    rows[:] = [r for r in rows if r["case_id"] != "tar-output-space"]
                data["summary"]["PASS"] = sum(r["status"] == "PASS" for r in rows)
                self.check(TAR, self.save(data), 2)

    def test_redactions_and_invalid_rows(self):
        for key, value in (("status", "INCONCLUSIVE"), ("status", "ERROR"),
                           ("exit_code", True), ("reason", "PRIVATE"),
                           ("exact_name", 1), ("case_id", "PRIVATE"),
                           ("value", "<custom>"), ("actual_file", "<redacted>"),
                           ("expected_file", "<redacted>"), ("run", False)):
            with self.subTest(key=key):
                data = deepcopy(self.report)
                data["results"][0][key] = value
                path = self.save(data)
                self.check(path, path, 2)

    def test_malformed_input_and_limits(self):
        self.check(TAR, self.output, 2)
        for raw in ('{"x":1,"x":2}', 'PRIVATE', '[]', '{"schema_version":true}',
                    '{"schema_version":1}', '{"x":NaN}'):
            self.output.write_text(raw, encoding="utf-8")
            self.check(self.output, TAR, 2)
        self.report["summary"]["PASS"] += 1
        self.check(TAR, self.save(self.report), 2)
        with patch("pathmatrix.compare._LIMIT", 10):
            self.assertIn("8 MiB", self.check(TAR, TAR, 2))
