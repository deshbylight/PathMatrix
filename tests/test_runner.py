"""Real child processes and failure modes, no FFmpeg or tar installation required."""
import contextlib
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from pathmatrix import cli
from pathmatrix.runner import run, select_cases
from pathmatrix.scenario import Scenario
from pathmatrix.workspace import Workspace

PROGRAM = r"""
from pathlib import Path
import sys,time
mode, out = sys.argv[1:]
if out == 'report.txt' and mode != 'badcontrol': mode = 'ok'
print('SENSITIVE-STDERR', file=sys.stderr)
if mode == 'nonzero': sys.exit(7)
if mode == 'timeout': time.sleep(20)
if mode == 'extra': Path('extra.txt').write_text('2')
if mode == 'huge': Path(out).write_bytes(b'x' * (2**20+1)); sys.exit(0)
if mode == 'private': out = 'Personal-name-234.txt'
if mode != 'badcontrol': Path(out).write_bytes(b'PathMatrix sample\n')
"""


def spec(mode, values=("report", "café")):
    return Scenario(mode, sys.executable, ("-I", "-B", "-c", PROGRAM, mode, "{output}"),
                    ".txt", "sample", values, 4 if mode == "timeout" else 10)


def pair(mode, repeat=1):
    return run(select_cases([spec(mode)], mode+"-output-accent"), repeat)


@contextlib.contextmanager
def temporary_root(folder):
    previous = tempfile.tempdir
    tempfile.tempdir = str(folder)
    try:
        yield
    finally:
        tempfile.tempdir = previous


class RunnerTests(unittest.TestCase):
    def test_self_test_exercises_oracle(self):
        report = cli.demo()
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["summary"]["FAIL"], 3)
        self.assertEqual({row["exit_code"] for row in report["results"]}, {0})
        with patch("pathmatrix.runner.validate", return_value=None):
            self.assertEqual(cli.demo()["status"], "ERROR")

    def test_controls_and_labels(self):
        cases = select_cases([spec("ok")], "ok-cwd-accent")
        self.assertEqual([x.case_id for x in cases], ["ok-cwd-ascii", "ok-cwd-accent"])
        self.assertEqual(cases[1].directory, "café")
        self.assertEqual(cases[1].filename, "report.txt")
        with self.assertRaises(ValueError):
            select_cases([spec("ok")], "not-found")
        for bad in ("..", "unknown", "bad.toml"):
            with self.assertRaises(ValueError):
                select_cases([spec("ok")], bad)

    def test_isolation_and_repeat(self):
        with tempfile.TemporaryDirectory() as d, temporary_root(d):
            neighbor = Path(d) / "existing.txt"
            neighbor.write_text("unchanged")
            r = run(select_cases([spec("ok", ("report", "my report", "отчёт", "你好", "test_🎬"))]), 2)
            self.assertEqual(r["summary"]["PASS"], 20)
            self.assertEqual(list(Path(d).iterdir()), [neighbor])
            self.assertEqual(neighbor.read_text(), "unchanged")

    def test_nonzero_and_extra(self):
        r = pair("nonzero")
        self.assertEqual(r["status"], "FAIL")
        self.assertEqual(r["results"][1]["exit_code"], 7)
        r = pair("extra")
        self.assertEqual(r["status"], "INCONCLUSIVE")
        self.assertEqual(r["results"][1]["reason"], "ambiguous_outputs")
        self.assertEqual(pair("huge")["results"][1]["reason"], "output_too_large")

    def test_missing_program_and_filter(self):
        with patch("pathmatrix.runner.resolve", return_value=None):
            report = pair("ok")
            self.assertEqual(report["summary"]["INCONCLUSIVE"], 2)
            self.assertEqual(report["results"][0]["reason"], "program_not_found")
        ff = cli.load(cli.config("ffmpeg"))
        with patch("pathmatrix.runner.resolve", return_value=sys.executable), \
                patch("pathmatrix.runner._probe", return_value=("1", {"psnr"})), \
                patch("pathmatrix.runner._execute") as launch:
            report = run(select_cases(ff, "vmaf-output-cyrillic"), 1)
            launch.assert_not_called()
            self.assertEqual(report["results"][1]["reason"], "filter_unavailable")

    def test_control_failure_skips_unreliable_variants(self):
        r = pair("badcontrol")
        self.assertEqual(r["summary"]["INCONCLUSIVE"], 2)
        self.assertEqual(r["results"][0]["reason"], "control_failed")
        self.assertIsNone(r["results"][1]["exit_code"])

    def test_disagreeing_repeats(self):
        with patch("pathmatrix.runner.validate", side_effect=[None, None, None, "unstable"]):
            r = pair("ok", 2)
            self.assertEqual(r["summary"]["INCONCLUSIVE"], 2)
            self.assertEqual(r["results"][1]["reason"], "inconsistent_repeats")
            self.assertEqual(r["results"][-1]["observation"], "unstable")

    def test_timeout_preserves_workspace(self):
        with tempfile.TemporaryDirectory() as d, temporary_root(d), contextlib.redirect_stderr(io.StringIO()):
            r = pair("timeout")
            self.assertEqual(r["results"][0]["status"], "PASS")
            self.assertEqual(r["results"][1]["reason"], "timeout")
            self.assertEqual(r["status"], "INCONCLUSIVE")
            self.assertEqual(len(list(Path(d).iterdir())), 1)
            self.assertNotIn(d, json.dumps(r))

    def test_interruption_preserves_workspace_and_returns_130(self):
        errors = io.StringIO()
        with tempfile.TemporaryDirectory() as d, temporary_root(d), contextlib.redirect_stderr(errors):
            with patch("pathmatrix.runner.subprocess.run", side_effect=KeyboardInterrupt):
                self.assertEqual(cli.main(["demo"]), 130)
            self.assertIn("Interrupted", errors.getvalue())
            self.assertIn("retained workspace", errors.getvalue())
            self.assertEqual(len(list(Path(d).iterdir())), 1)

    def test_cleanup_refuses_nested_directory_or_hardlink(self):
        with tempfile.TemporaryDirectory() as d, temporary_root(d):
            space = Workspace()
            cwd = space.prepare("wd", False)
            (cwd / "unknown").mkdir()
            self.assertFalse(space.clean())
            (cwd / "unknown").rmdir()
            other = Path(d) / "other"
            other.write_text("untouched")
            os.link(other, cwd / "linked")
            self.assertFalse(space.clean())
            self.assertTrue((cwd / "linked").samefile(other))
            self.assertEqual(other.read_text(), "untouched")

    def test_privacy(self):
        r = run(select_cases([spec("private", ("report", "ProjectNameSensitive"))]), 1)
        exported = json.dumps(cli.public_report(r))
        self.assertNotIn("ProjectNameSensitive", exported)
        self.assertNotIn("private", exported)
        self.assertNotIn("Personal-name", exported)
        self.assertNotIn("SENSITIVE-STDERR", exported)
        self.assertNotIn("python.exe", exported)
        self.assertEqual(r["results"][1]["reason"], "wrong_name")

    def test_custom_suffix_not_exposed_with_builtin_label(self):
        scenario = replace(spec("ok"), name="tar", suffix=".ProjectSecret")
        report = run(select_cases([scenario]), 1)
        self.assertEqual(report["status"], "PASS")
        self.assertNotIn("ProjectSecret", json.dumps(cli.public_report(report)))

    def test_plan_cannot_launch(self):
        capture = io.StringIO()
        with patch.object(subprocess, "run", side_effect=AssertionError), contextlib.redirect_stdout(capture):
            self.assertEqual(cli.main(["plan", "ffmpeg", "--repeat", "2"]), 0)
        self.assertIn("48 planned runs", capture.getvalue())
        self.assertIn("libvmaf-output-cyrillic", capture.getvalue())

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stderr(io.StringIO()):
            old = Path(d) / "saved.json"
            old.write_text("previous")
            self.assertEqual(cli.main(["demo", "--report", str(old)]), 2)
            self.assertEqual(old.read_text(), "previous")
            self.assertEqual(cli.main(["run", "tar", "--repeat", "0"]), 2)

    def test_command_exit_codes(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            for status, code in [("PASS", 0), ("FAIL", 1), ("INCONCLUSIVE", 2), ("ERROR", 2)]:
                with patch("pathmatrix.cli.run", return_value={"status":status}), \
                     patch("pathmatrix.cli._show"):
                    self.assertEqual(cli.main(["run", "tar"]), code)
