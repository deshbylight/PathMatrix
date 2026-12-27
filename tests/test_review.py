"""Exercise the diagnostic reader with offline Windows observations and bad inputs."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pathmatrix import diagnostics
from pathmatrix.compare import compare_files, review_file


FIXTURES = Path(__file__).resolve().parents[1] / "benchmarks" / "windows"
PRIVATE = "PRIVATE-record"


def fixture(name="tar"):
    path = FIXTURES / f"native-{name}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(pathmatrix_version="0.1.0rc1", diagnostic_profile=name + "-v1")
    data["program_versions"] = {k: v.split("-")[0] for k, v in data["program_versions"].items()}
    return data


def update_pair(data, case_id, **changes):
    pair = [r for r in data["results"] if r["case_id"] == case_id]
    assert len(pair) == 2
    for row in pair:
        row.update(changes)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / f"{PRIVATE}.json"

    def save(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")
        return self.path

    def invoke(self, expected, command, *args):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = command(*args)
        text = output.getvalue()
        self.assertNotIn(PRIVATE, text)
        self.assertNotIn("\x1b", text)
        self.assertEqual(code, expected, text)
        return text

    def reject(self, data):
        path = self.save(data)
        self.invoke(2, review_file, path)
        self.invoke(2, compare_files, path, path)

    def test_saved_windows_profiles(self):
        for name, count, case in (("tar", 28, "tar-output-accent"),
                                  ("ffmpeg", 48, "libvmaf-output-cyrillic")):
            with self.subTest(preset=name):
                data = fixture(name)
                self.assertEqual(len(data["results"]), count)
                data["results"].reverse()
                diagnostics.validate(data)
                text = self.invoke(0, review_file, self.save(data))
                for detail in (case, "1251", "3.12.2", "wrong_name"):
                    self.assertIn(detail, text)
                self.invoke(0, compare_files, self.path, self.path)

    def test_no_program_launch_or_network_on_review(self):
        with patch("subprocess.Popen", side_effect=AssertionError), \
                patch("os.system", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError), \
                patch("pathmatrix.diagnostics.run", side_effect=AssertionError):
            data = fixture()
            self.invoke(0, review_file, self.save(data))
            self.invoke(0, compare_files, self.path, self.path)
            data["command"] = ["echo", PRIVATE]
            self.reject(data)

    def test_export_removes_build_suffix_and_extra_fields(self):
        raw = fixture("ffmpeg")
        raw["program_versions"]["libvmaf"] += "-build-" + PRIVATE
        raw["program_versions"]["psnr"] = PRIVATE
        raw["environment"]["user"] = raw["results"][0]["stderr"] = raw["cwd"] = PRIVATE
        with patch("pathmatrix.diagnostics.os") as system, \
                patch("pathmatrix.diagnostics.run", return_value=raw):
            system.name = "nt"
            data = diagnostics.collect("ffmpeg")
        self.assertNotIn(PRIVATE, json.dumps(data))
        self.assertEqual(data["program_versions"], {"libvmaf": "9.0.2", "psnr": None})
        self.invoke(0, review_file, self.save(data))

    def test_reject_extra_fields_at_every_level(self):
        for key in ("root", "environment", "program_versions", "summary", "row"):
            with self.subTest(level=key):
                data = fixture()
                target = {"root": data, "row": data["results"][0]}.get(key, data.get(key))
                target[PRIVATE] = "do not print"
                self.reject(data)

    def test_reject_private_values_even_in_existing_fields(self):
        payload = PRIVATE + "\r\n\x1b[31m" + "\u202e"
        for section, key in (
            ("root", "pathmatrix_version"), ("environment", "system"),
            ("environment", "python"), ("environment", "os_version"),
            ("program_versions", "tar"), ("row", "case_id"),
            ("row", "filter"), ("row", "changed"), ("row", "value"),
            ("row", "reason"), ("row", "observation"), ("row", "expected_file"),
            ("row", "actual_file"),
        ):
            with self.subTest(section=section, key=key):
                data = fixture()
                target = {"root": data, "row": data["results"][0]}.get(section, data.get(section))
                target[key] = "1.0-" + payload
                self.reject(data)

    def test_invalid_profiles_and_ordinary_exports(self):
        for name in ("tar", "ffmpeg"):
            self.invoke(2, review_file, FIXTURES / f"native-{name}.json")
        for profile in ("tar-v2", "ffmpeg-v1", "../" + PRIVATE, None, {}, []):
            data = fixture()
            data["diagnostic_profile"] = profile
            self.reject(data)

    def test_malformed_and_duplicate_json(self):
        self.invoke(2, review_file, self.path)
        raw = json.dumps(fixture()).encode()
        for content in (
            b'{"schema_version":1,"private":"PRIVATE-record"',
            b"\xff", b"[]", b"[" * 2000 + b"]" * 2000,
            b'{"diagnostic_profile":"PRIVATE-record",' + raw[1:],
            raw.replace(b'"python_bits": 64', b'"python_bits": NaN'),
            raw.replace(b'"system":', b'"system":"PRIVATE-record","system":'),
        ):
            with self.subTest(size=len(content)):
                self.path.write_bytes(content)
                self.invoke(2, review_file, self.path)
                self.invoke(2, compare_files, self.path, self.path)

    def test_incomplete_duplicate_and_incorrect_totals(self):
        for mode in ("missing", "duplicate", "count", "status", "case", "bool", "negative"):
            with self.subTest(mode=mode):
                data = fixture()
                rows = data["results"]
                if mode == "missing":
                    rows.pop()
                    data["summary"]["PASS"] -= 1
                elif mode == "duplicate":
                    rows[-1] = deepcopy(rows[0])
                elif mode == "count":
                    data["summary"]["PASS"] += 1
                elif mode == "status":
                    data["status"] = "PASS"
                elif mode == "case":
                    rows[0]["expected_file"] = rows[0]["actual_file"] = "my report.tar"
                elif mode == "bool":
                    rows[0]["run"] = True
                else:
                    rows[0]["duration_ms"] = -1
                self.reject(data)

    def test_conflicting_repeats_even_with_same_status(self):
        for key, value in (("exit_code", 2), ("content_ok", False)):
            with self.subTest(key=key):
                data = fixture()
                case = "tar-output-cjk" if key == "exit_code" else "tar-output-accent"
                next(r for r in data["results"] if r["case_id"] == case)[key] = value
                self.reject(data)

    def test_wrong_name_is_distinct_from_missing_content(self):
        data = fixture()
        update_pair(data, "tar-output-accent", reason="missing_output")
        self.reject(data)

    def test_failure_reason_must_match_the_checker(self):
        data = fixture()
        update_pair(data, "tar-output-accent", reason="invalid_psnr_row",
                    actual_file="café.tar", exact_name=True, content_ok=False)
        self.reject(data)

    def test_redaction_allows_review_but_never_skips_other_checks(self):
        data = fixture()
        update_pair(data, "tar-output-accent", actual_file="<redacted>")
        self.invoke(0, review_file, self.save(data))
        self.invoke(2, compare_files, self.path, self.path)
        update_pair(data, "tar-output-space", exit_code=7)
        self.reject(data)

    def test_inconclusive_or_error_does_not_hide_impossible_pass(self):
        for reason, verdict in (("timeout", "INCONCLUSIVE"),
                                ("workspace_or_validation_error", "ERROR")):
            with self.subTest(verdict=verdict):
                data = fixture()
                update_pair(data, "tar-output-accent", status=verdict, reason=reason,
                            actual_file=None, exit_code=None, content_ok=None)
                data["summary"][verdict] = 2
                data["summary"]["FAIL"] -= 2
                data["status"] = verdict
                self.invoke(0, review_file, self.save(data))
                self.invoke(2, compare_files, self.path, self.path)
                update_pair(data, "tar-output-space", content_ok=False)
                self.reject(data)
