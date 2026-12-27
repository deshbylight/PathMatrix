"""Comparison checks use real saved reports and controlled one-variable changes."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pathmatrix.compare import compare_files, diff_rows


CASES = Path(__file__).resolve().parents[1] / "docs" / "cases"
TAR = CASES / "windows-tar-0.1.0a1.json"
FFMPEG = CASES / "windows-ffmpeg-0.1.0a1.json"
ACP = CASES.parents[1] / "benchmarks" / "windows" / "acp"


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

    def json_result(self, before, after, code, policy="regression"):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr), \
                patch("subprocess.run", side_effect=AssertionError):
            actual = compare_files(before, after, fail_on=policy, json_output=True)
        self.assertEqual(stderr.getvalue(), "")
        self.assertNotIn("PRIVATE", stdout.getvalue())
        self.assertEqual(len(stdout.getvalue().splitlines()), 1)
        data = json.loads(stdout.getvalue())
        self.assertEqual(actual, code, data.get("error"))
        self.assertEqual(data["mode"], "compare")
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["fail_on"], policy)
        self.assertEqual(data["status"], ("PASS", "FAIL", "INCONCLUSIVE")[code])
        return data

    def test_regression_policy_on_recorded_acp_runs(self):
        baseline, fixed = ACP / "default.json", ACP / "UTF-8.json"
        improved = self.json_result(baseline, fixed, 0)
        self.assertEqual(improved["summary"], {
            "total": 16, "unchanged_passes": 12, "existing_failures": 0,
            "changed_failures": 0, "fixes": 4, "regressions": 0, "changed": 4,
        })
        self.assertEqual([r["outcome"] for r in improved["results"]].count("fix"), 4)
        self.assertEqual(self.json_result(fixed, baseline, 1)["summary"]["regressions"], 4)
        self.assertEqual(self.json_result(baseline, fixed, 1, "change")["summary"],
                         improved["summary"])
        changed = self.json_result(baseline, ACP / "en-US.json", 0)
        self.assertEqual(changed["summary"]["changed_failures"], 4)
        self.assertEqual(changed["summary"]["regressions"], 0)
        self.assertEqual(self.json_result(baseline, baseline, 0)["summary"]["existing_failures"], 4)

    def test_human_gate_separates_status_from_number_of_changes(self):
        baseline, fixed = ACP / "default.json", ACP / "UTF-8.json"
        stream = StringIO()
        with redirect_stdout(stream):
            self.assertEqual(compare_files(baseline, fixed, fail_on="regression"), 0)
        self.assertIn("Regression check: PASS", stream.getvalue())
        self.assertIn("changed: 4, FAIL -> PASS: 4, PASS -> FAIL: 0", stream.getvalue())

    def test_equal_totals_do_not_mask_regressions(self):
        for r in self.report["results"]:
            if r["case_id"] == "tar-output-accent":
                r.update(actual_file=r["expected_file"], exact_name=True, status="PASS", reason="ok")
            elif r["case_id"] == "tar-output-cyrillic":
                r.update(actual_file=None, exact_name=False, status="FAIL", reason="nonzero_exit",
                         exit_code=1, content_ok=None)
        self.report["results"].reverse()
        result = self.json_result(TAR, self.save(self.report), 1)
        self.assertEqual(result["summary"], {
            "total": 28, "unchanged_passes": 18, "existing_failures": 6,
            "changed_failures": 0, "fixes": 2, "regressions": 2, "changed": 4,
        })
        self.assertEqual(len(result["results"]), 28)
        regressions = [r for r in result["results"] if r["outcome"] == "regression"]
        self.assertEqual([(r["case_id"], r["run"]) for r in regressions],
                         [("tar-output-cyrillic", 1), ("tar-output-cyrillic", 2)])
        self.assertEqual(regressions[0]["before"], {"status": "PASS", "reason": "ok",
                                                   "exit_code": 0})
        self.assertEqual(regressions[0]["after"], {"status": "FAIL", "reason": "nonzero_exit",
                                                  "exit_code": 1})
        self.assertIn("content_ok", regressions[0]["changed_fields"])

    def test_gate_requires_stable_repetitions(self):
        r = next(r for r in self.report["results"] if r["reason"] == "wrong_name")
        r["actual_file"] = "PRIVATE-conflicting-name"
        path = self.save(self.report)
        self.check(TAR, path, 1)  # legacy mode can still inspect an individual change
        for pair in ((TAR, path), (path, TAR), (path, path)):
            data = self.json_result(*pair, 2)
            self.assertIn("repeat", data["error"])
            self.assertIsNone(data["summary"])
            self.assertEqual(data["results"], [])

    def test_inconclusive_or_unreadable_json_never_passes_gate(self):
        self.report["status"] = "INCONCLUSIVE"
        path = self.save(self.report)
        for end in (path, path.with_name("PRIVATE-missing.json"), FFMPEG):
            result = self.json_result(TAR, end, 2)
            self.assertIn("error", result)
            self.assertEqual(result["results"], [])
        self.output.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
        self.assertIn("duplicate", self.json_result(TAR, self.output, 2)["error"])

    def test_custom_values_and_content_errors_are_private(self):
        self.report["environment"]["python"] = "PRIVATE-build"
        self.report["program_versions"] = {"PRIVATE-filter": "PRIVATE-version"}
        for r in self.report["results"]:
            r.update(filter="PRIVATE-filter",
                     case_id=r["case_id"].replace("tar-", "PRIVATE-filter-", 1))
            if r["reason"] == "wrong_name":
                r.update(actual_file=r["expected_file"], exact_name=True,
                         content_ok=False, reason="PRIVATE-details")
        path = self.save(self.report)
        result = self.json_result(path, path, 0)
        self.assertNotIn(".tar", json.dumps(result))
        ids = {(r["case_id"], r["run"]) for r in result["results"]}
        self.assertEqual(len(ids), 28)
        self.assertTrue(all(name.startswith("custom-") for name, run in ids))
        self.assertIn("other", {r["before"]["reason"] for r in result["results"]})

    def test_diff_rejects_misaligned_or_incomplete_rows(self):
        first, second = self.report["results"][:2]
        for before, after in (([], []), ([first], []), ([first], [second]),
                              ([first], [dict(first, status="INCONCLUSIVE")])):
            with self.assertRaises(ValueError):
                diff_rows(before, after)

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
