"""Run the actual GitHub Action entry point from an unrelated checkout."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/github_action.py"
GOOD = ROOT / "benchmarks/windows/acp/UTF-8.json"
BAD = GOOD.with_name("default.json")


class ActionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="Private Marker ")
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        # A caller's file must not shadow the action or its imports.
        (self.work / "pathmatrix.py").write_text("raise SystemExit(90)", encoding="ascii")

    def invoke(self, expected, **settings):
        outputs = self.work / "step outputs"
        summary = self.work / "step summary"
        outputs.write_text("untouched=1\n", encoding="utf-8")
        summary.write_text("", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith("PM_")}
        env.update(GITHUB_OUTPUT=str(outputs), GITHUB_STEP_SUMMARY=str(summary))
        env.update({"PM_" + k.upper(): str(v) for k, v in settings.items()})
        proc = subprocess.run([sys.executable, "-I", "-B", SCRIPT], cwd=self.work,
                              capture_output=True, env=env, timeout=60)
        self.assertEqual(proc.returncode, expected, proc.stderr)
        content = outputs.read_text(encoding="utf-8")
        data = dict(line.split("=", 1) for line in content.splitlines())
        self.assertEqual(len(content.splitlines()), 9)
        self.assertEqual(data["untouched"], "1")
        self.assertEqual(data["exit-code"], str(expected))
        self.assertEqual(data["status"], ("PASS", "FAIL", "INCONCLUSIVE")[expected])
        note = summary.read_text(encoding="utf-8")
        self.assertIn(data["status"], note)
        for marker in ("Private Marker", "::warning::", "injected=value"):
            self.assertNotIn(marker, content + note + str(proc.stdout) + str(proc.stderr))
        return data

    def test_offline_regression_and_reverse(self):
        data = self.invoke(1, before=GOOD, after=BAD, report="new report.json")
        self.assertEqual((data["regressions"], data["report-written"]), ("4", "true"))
        diff = json.loads((self.work / "new report.json").read_bytes())
        self.assertEqual(diff["summary"]["regressions"], 4)
        data = self.invoke(0, before=BAD, after=GOOD)
        self.assertEqual((data["fixes"], data["report-written"]), ("4", "false"))

    def test_non_destructive_and_inconclusive(self):
        dest = self.work / "prior.json"
        dest.write_text("keep", encoding="ascii")
        data = self.invoke(2, before=BAD, after=GOOD, report=dest)
        self.assertEqual(dest.read_bytes(), b"keep")
        self.assertEqual(data["report-written"], "false")
        data = self.invoke(2, scenario="tar", baseline=sys.executable,
                           candidate="Private Marker.exe", report="bad.json")
        self.assertEqual((data["total"], data["regressions"]), ("", ""))
        self.assertIsNone(json.loads((self.work / "bad.json").read_bytes())["summary"])

    def test_incomplete_or_mixed_inputs_are_rejected(self):
        for inputs in ({}, {"before": GOOD}, {"before": GOOD, "after": BAD, "scenario": "tar"},
                       {"before": GOOD, "after": BAD, "repeat": "2"},
                       {"scenario": "tar", "baseline": "a", "candidate": "b",
                        "repeat": "2\n::warning::\ninjected=value"}):
            with self.subTest(inputs=tuple(inputs)):
                self.assertEqual(self.invoke(2, **inputs)["report-written"], "false")

    def test_live_case_and_repeat(self):
        data = self.invoke(0, scenario=ROOT / "benchmarks/windows/tarfile.toml",
                           baseline=sys.executable, candidate=sys.executable,
                           case="scenario-1-output-macron", repeat="1", report="live.json")
        self.assertEqual((data["total"], data["fixes"]), ("2", "0"))
        self.assertEqual(data["existing-failures"], "0")
        self.assertEqual(data["changed-failures"], "0")
        self.assertNotIn(b"Private Marker", (self.work / "live.json").read_bytes())
