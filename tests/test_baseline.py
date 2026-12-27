"""Verify the frozen observation separately from current FFmpeg behavior."""

import contextlib
from itertools import product
import io
import json
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "docs/cases/ffmpeg-path-tests.json"
COMPARE = runpy.run_path(str(ROOT / "tools/compare_baseline.py"))["compare"]
NAMES = ("report", "my report", "café", "отчёт", "你好", "test_🎬")


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))

    def test_matrix_has_every_combination_once(self):
        rows = self.data["main_runs"]
        keys = [(r["run"], r["filter"], r["changed"], r["value"]) for r in rows]
        expected = product(
            (1, 2), ("libvmaf", "psnr"), ("working_directory", "output_filename"), NAMES
        )
        self.assertCountEqual(keys, expected)
        self.assertEqual(len(self.data["preliminary"]), 4)
        self.assertTrue(all(r["run"] == 0 for r in self.data["preliminary"]))
        self.assertEqual(self.data["environment"]["system_ansi_code_page"], 1251)

    def test_history_has_eight_silent_name_changes_and_valid_controls(self):
        rows = self.data["main_runs"]
        failures = []
        for r in rows:
            stem = "report" if r["changed"] == "working_directory" else r["value"]
            suffix = ".json" if r["filter"] == "libvmaf" else ".log"
            self.assertEqual(r["expected_file"], stem + suffix)
            self.assertEqual(r["exit_code"], 0)
            self.assertIs(r["six_frame_records"], True)
            self.assertEqual(r["exact_name"], r["actual_file"] == r["expected_file"])
            if not r["exact_name"]:
                self.assertEqual((r["filter"], r["changed"]), ("libvmaf", "output_filename"))
                failures.append((r["run"], r["value"]))
        self.assertCountEqual(failures, product((1, 2), NAMES[2:]))
        self.assertEqual(self.data["counts"]["wrong_name"], len(failures))


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        rows = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))["main_runs"]
        for row in rows:
            row["content_ok"] = row.pop("six_frame_records")
            row["status"] = "PASS" if row["exact_name"] else "FAIL"
        self.report = {"schema_version": 1, "results": rows}
        self.rows = rows
        self.log = io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.log))

    def test_reordering_does_not_change_identity(self):
        self.rows.reverse()
        self.assertEqual(COMPARE(self.report, strict=True), 0)
        self.assertIn("Changed: 0, missing: 0, extra: 0", self.log.getvalue())

    def test_fixed_build_can_pass_all_cases(self):
        for row in self.rows:
            row.update(status="PASS", actual_file=row["expected_file"], exact_name=True)
        self.assertEqual(COMPARE(self.report), 0)
        self.assertIn("Changed: 8", self.log.getvalue())
        self.assertIn("0 misnamed files. PASS=48", self.log.getvalue())
        self.assertEqual(COMPARE(self.report, strict=True), 1)

    def test_check_values_are_compared_independently(self):
        self.rows[0].update(exit_code=3, content_ok=False, status="FAIL")
        self.assertEqual(COMPARE(self.report, strict=True), 1)
        self.assertIn("exit_code 0 -> 3", self.log.getvalue())
        self.assertIn("content_ok True -> False", self.log.getvalue())

    def test_ambiguous_matrix_is_rejected(self):
        self.rows[0]["status"] = "INCONCLUSIVE"
        self.assertEqual(COMPARE(self.report), 2)
        self.rows.pop(0)
        self.assertEqual(COMPARE(self.report), 2)
        self.assertIn("missing: 1", self.log.getvalue())
        self.rows.append(self.rows[0])
        with self.assertRaisesRegex(ValueError, "duplicate case"):
            COMPARE(self.report)

    def test_unknown_format_and_malformed_fields_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "schema_version"):
            COMPARE({"schema_version": True})
        self.rows[0]["exit_code"] = False
        with self.assertRaisesRegex(ValueError, "invalid result fields"):
            COMPARE(self.report)
