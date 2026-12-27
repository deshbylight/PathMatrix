"""Recheck the shipped comparisons without using external programs or network."""
import contextlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest
from unittest.mock import patch

from pathmatrix.cli import main
from pathmatrix.runner import environment_info

ROOT = Path(__file__).resolve().parents[1]
WIN = ROOT / "benchmarks" / "windows"


class WindowsReportTests(unittest.TestCase):
    def compare(self, a, b, expected):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf), \
                patch("subprocess.run", side_effect=AssertionError):
            code = main(["compare", str(WIN / a), str(WIN / b)])
        self.assertEqual(code, expected, buf.getvalue())
        return buf.getvalue()

    def test_real_reports_match_between_architectures(self):
        text = self.compare("py64-tar.json", "wow64-tar.json", 0)
        self.assertIn("python_bits (64 -> 32)", text)
        self.assertIn("Compared: 28, changed: 0", text)
        text = self.compare("native-ffmpeg.json", "wow64-ffmpeg.json", 0)
        self.assertIn("Compared: 48, changed: 0", text)
        self.compare("native-tar.json", "wow64-ffmpeg.json", 2)

    def test_acp_reports_separate_changed_names_from_recoveries(self):
        text = self.compare("acp/default.json", "acp/en-US.json", 1)
        self.assertIn("changed: 4, FAIL -> PASS: 0", text)
        self.assertIn("1251 -> 1252", text)
        text = self.compare("acp/default.json", "acp/UTF-8.json", 1)
        self.assertIn("FAIL -> PASS: 4", text)
        self.assertIn("1251 -> 65001", text)

    def test_actual_runner_bitness(self):
        env = environment_info()
        self.assertEqual(env["python_bits"], struct.calcsize("P") * 8)
        if os.name == "nt":
            self.assertGreater(env["process_ansi_code_page"], 0)

    def test_saved_competitor_observations(self):
        def read(name):
            return json.loads((WIN.parent / name).read_bytes())
        baseline = read("windows/native-tar.json")["results"]
        script = read("scripttest/windows-x64.json")["rows"]
        memex = read("memex/windows-x64.json")["results"]
        atago = read("atago/results.json")["iterations"]
        direct = [json.loads(line) for line in (WIN / "direct-tar.jsonl").read_bytes().splitlines()]
        self.assertEqual([len(x) for x in (baseline, direct, script, memex)], [28] * 4)
        self.assertEqual(sum(map(len, atago.values())), 28)
        fields = ("run", "changed", "value", "expected_file", "actual_file", "exit_code")
        for a, b, c, d in zip(baseline, direct, script, memex):
            for other in (b, c, d):
                for key in fields:
                    self.assertEqual(other[key], a[key])
            for other in (b, c):
                for key in ("exact_name", "content_ok"):
                    self.assertEqual(other[key], a[key])
            self.assertEqual(atago[a["case_id"]][a["run"] - 1],
                             {"PASS": "passed", "FAIL": "failed"}[a["status"]])
            self.assertTrue(d["flagged"])

    def test_utf8_pipe_preserves_names_under_legacy_encoding(self):
        # Force the old stream encoding even for the isolated embedded distribution.
        args = [sys.executable, "-I", "-B", "-c",
                "import runpy,sys;sys.stdout.reconfigure(encoding='cp1251');"
                "sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')",
                str(ROOT / "pm.py"), "plan", "tar"]
        result = subprocess.run(args, stdout=subprocess.PIPE, timeout=30, check=True)
        text = result.stdout.decode("utf-8")
        for name in ("отчёт.tar", "café.tar", "你好.tar", "test_🎬.tar"):
            self.assertIn(name, text)
