"""Integration checks with two independent executable paths and real child processes."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import venv

from pathmatrix import cli


# Two installations of Python model two builds of the same tiny file writer.
# The build under test fixes the accent and breaks the macron, both on exit 0.
_WRITER = """
from pathlib import Path
import sys
build = Path(sys.prefix).name
name = sys.argv[1]
if name.startswith('PrivateMarker'):
    sys.exit(1)
if (build, name) in [('reference', 'café.txt'), ('trial', 'Ā.txt')]:
    name = 'renamed.txt'
Path(name).write_bytes(b'PathMatrix sample\\n')
"""


class BuildCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        for build in ("reference", "trial"):
            venv.EnvBuilder(with_pip=False, symlinks=False).create(cls.root / build)
        relative = "Scripts/python.exe" if os.name == "nt" else "bin/python"
        cls.old = cls.root / "reference" / relative
        cls.new = cls.root / "trial" / relative

    def setUp(self):
        self.config = self.root / "private-case.toml"
        self.config.write_text(
            'version=1\nvalues=["report","café","Ā","PrivateMarkerValue"]\n'
            '[[scenarios]]\nname="PrivateMarkerTool"\nprogram="nonexistent"\n'
            'suffix=".txt"\ncheck="sample"\nargs=' +
            json.dumps(["-I", "-B", "-c", _WRITER, "{output}"]) + "\n", encoding="utf-8")

    def invoke(self, *extra, baseline=None, candidate=None, human=False):
        args = ["check", str(self.config), "--baseline", str(baseline or self.old),
                "--candidate", str(candidate or self.new), *map(str, extra)]
        if not human:
            args.append("--json")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(args)
        for marker in ("PrivateMarker", str(self.root), "nonexistent", "renamed.txt"):
            self.assertNotIn(marker, out.getvalue() + err.getvalue())
        return code, out.getvalue() if human else json.loads(out.getvalue())

    def test_fixes_do_not_cancel_regressions_and_report_matches_stdout(self):
        dest = self.root / "comparison.json"
        code, result = self.invoke("--report", dest)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(dest.read_bytes()), result)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["repeat"], 2)
        self.assertEqual(result["summary"], {
            "total": 16, "regressions": 2, "fixes": 2, "existing_failures": 2,
            "changed_failures": 0, "unchanged_passes": 10, "changed": 4,
        })
        failed = [r for r in result["results"] if r["outcome"] == "regression"]
        self.assertEqual([r["run"] for r in failed], [1, 2])
        self.assertEqual(failed[0]["case_id"], "scenario-1-output-macron")
        self.assertEqual(failed[0]["after"]["reason"], "wrong_name")
        self.assertEqual(failed[0]["after"]["exit_code"], 0)

    def test_reverse_direction_and_control(self):
        case = ("--case", "PrivateMarkerTool-output-macron", "--repeat", 1)
        code, data = self.invoke(*case, baseline=self.new, candidate=self.old)
        self.assertEqual((code, data["summary"]["fixes"], data["summary"]["total"]), (0, 1, 2))
        code, text = self.invoke(*case, human=True)
        self.assertEqual(code, 1)
        self.assertIn("ok -> wrong_name", text)

    def test_existing_failures_are_reported_but_do_not_block(self):
        code, data = self.invoke("--case", "scenario-1-output-case4", candidate=self.old)
        self.assertEqual(code, 0)
        self.assertTrue(data["same_binary"])
        self.assertEqual(data["summary"]["existing_failures"], 2)

    def test_unavailable_build_or_invalid_policy_never_executes(self):
        with patch("pathmatrix.check.run") as run:
            with patch("pathmatrix.check.resolve", return_value=str(self.new)):
                self.assertEqual(self.invoke()[0], 2)
            code, data = self.invoke(candidate=self.root / "PrivateMarker.exe")
            self.assertEqual((code, data["status"]), (2, "INCONCLUSIVE"))
            for repeat in (0, 21):
                self.assertEqual(self.invoke("--repeat", repeat)[0], 2)
            self.assertEqual(self.invoke("--case", "bad")[0], 2)
            self.assertEqual(self.invoke("--report", self.config)[0], 2)
            protected = self.root / "existing.json"
            protected.write_bytes(b"keep")
            self.assertEqual(self.invoke("--report", protected)[0], 2)
            self.assertEqual(protected.read_bytes(), b"keep")
            run.assert_not_called()

    def test_bad_ascii_control_is_inconclusive(self):
        self.config.write_text(self.config.read_text(encoding="utf-8").replace(
            "name.startswith('PrivateMarker')", "name == 'report.txt'"), encoding="utf-8")
        code, data = self.invoke("--case", "PrivateMarkerTool-output-accent", "--repeat", 1)
        self.assertEqual(code, 2)
        self.assertIsNone(data["summary"])
        self.assertEqual(data["results"], [])
        self.assertIn("control_failed", {p["reason"] for p in data["problems"]})

    def test_rejects_mixed_programs_before_launch(self):
        with self.config.open("a", encoding="utf-8") as file:
            file.write('[[scenarios]]\nname="other"\nprogram="different"\n'
                       'args=["{output}"]\nsuffix=".txt"\ncheck="nonempty"\n')
        with patch("pathmatrix.check.run") as run:
            self.assertEqual(self.invoke()[0], 2)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
