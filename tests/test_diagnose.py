"""Verify the collection, voluntary handoff and comparison workflow."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pathmatrix import cli
from pathmatrix.diagnostics import validate, InvalidDiagnostic

CASES = Path(__file__).resolve().parents[1] / "benchmarks" / "windows"


def observation(name="tar"):
    return json.loads((CASES / f"native-{name}.json").read_bytes())


@unittest.skipUnless(os.name == "nt", "diagnose runs only on Windows")
class DiagnosisTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        self.file = self.directory / "result.json"

    def invoke(self, *args, status):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            self.assertEqual(cli.main(list(map(str, args))), status, stream.getvalue())
        return stream.getvalue()

    def test_collection_default_and_repeated_name(self):
        with contextlib.chdir(self.directory), patch("pathmatrix.diagnostics.run",
                                                     return_value=observation()) as run:
            self.invoke("diagnose", status=1)
            path = Path("pathmatrix-tar.json")
            data = path.read_bytes()
            self.assertEqual(len(json.loads(data)["results"]), 28)
            self.assertLess(len(data), 16384)
            self.invoke("diagnose", "tar", status=2)
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[1], 2)
            self.invoke("review", path, status=0)
            self.invoke("compare", path, CASES / "native-tar.json", status=0)

    def test_absent_tools_are_reviewable_and_inconclusive(self):
        for name in ("tar", "ffmpeg"):
            path = self.directory / (name + ".json")
            with patch("pathmatrix.runner.resolve", return_value=None), \
                    patch("subprocess.run", side_effect=AssertionError):
                self.invoke("diagnose", name, "--report", path, status=2)
                review = self.invoke("review", path, status=0)
                self.assertIn("program_not_found", review)
                self.invoke("compare", path, path, status=2)

    def test_missing_filter(self):
        with patch("pathmatrix.runner.resolve", return_value="ffmpeg.exe"), \
                patch("pathmatrix.runner._probe", return_value=("7.2-private", set())), \
                patch("subprocess.run", side_effect=AssertionError):
            self.invoke("diagnose", "ffmpeg", "--report", self.file, status=2)
        text = self.invoke("review", self.file, status=0)
        self.assertIn("filter_unavailable", text)
        self.assertNotIn("private", self.file.read_text(encoding="utf-8"))

    def test_export_is_an_allowlist(self):
        original = observation("ffmpeg")
        secret = "PRIVATE-wallet"
        original["environment"]["user"] = secret
        original["program_versions"]["psnr"] = "9.0.2-" + secret
        for row in original["results"]:
            row["local_path"] = secret
            if row["case_id"] == "libvmaf-output-accent":
                row["actual_file"] = secret
        with patch("pathmatrix.diagnostics.run", return_value=original):
            output = self.invoke("diagnose", "ffmpeg", "--report", self.file, status=1)
        self.assertNotIn(secret, output + self.file.read_text(encoding="utf-8"))
        self.assertIn("<redacted>", output)
        self.invoke("review", self.file, status=0)
        self.invoke("compare", self.file, self.file, status=2)

    def test_actual_handoff_and_recovered_cases(self):
        before = observation()
        after = observation()
        after["environment"].update(python_bits=32, system_ansi_code_page=65001)
        for row in after["results"]:
            if row["reason"] == "wrong_name":
                row.update(status="PASS", reason="ok", actual_file=row["expected_file"], exact_name=True)
        after["summary"].update(PASS=24, FAIL=4)
        other = self.directory / "other.json"
        with patch("pathmatrix.diagnostics.run", side_effect=(before, after)):
            self.invoke("diagnose", "tar", "--report", self.file, status=1)
            self.invoke("diagnose", "tar", "--report", other, status=1)
        text = self.invoke("compare", self.file, other, status=1)
        for detail in ("1251 -> 65001", "FAIL -> PASS: 4", "cafe.tar", "café.tar"):
            self.assertIn(detail, text)
        data = json.loads(self.file.read_bytes())
        row = data["results"][0]
        row.update(status="ERROR", reason="workspace_or_validation_error")
        data["summary"].update(PASS=19, ERROR=1)
        data["status"] = "ERROR"
        with self.assertRaises(InvalidDiagnostic):
            validate(data)

    def test_reject_unsafe_arguments_before_launch(self):
        with patch("pathmatrix.cli.collect", side_effect=AssertionError):
            self.invoke("diagnose", "tar", "--report", self.directory / "x.txt", status=2)
            self.invoke("diagnose", "tar", "--report", self.directory / "NUL.json", status=2)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                cli.main(["diagnose", "download.toml"])
            self.assertEqual(caught.exception.code, 2)
        self.assertEqual(list(self.directory.iterdir()), [])
