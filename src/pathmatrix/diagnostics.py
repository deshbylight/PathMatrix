"""A small, allowlisted v1 report for a predefined Windows experiment."""
from __future__ import annotations

from collections import Counter
import os
import re

from . import __version__
from .runner import LABELS, _safe_name, run, select_cases
from .scenario import config, load

PRESETS = ("tar", "ffmpeg")
_STEMS = ("report", "my report", "café", "отчёт", "你好", "test_🎬")
_PROFILES = {"tar-v1": ({"tar": ".tar"}, _STEMS + ("Ā",)),
             "ffmpeg-v1": ({"libvmaf": ".json", "psnr": ".log"}, _STEMS)}
_KEYS = {"schema_version", "pathmatrix_version", "diagnostic_profile", "environment",
         "program_versions", "summary", "status", "results"}
_ENV = {"system", "os_version", "python", "python_bits", "system_ansi_code_page",
        "process_ansi_code_page"}
_ROW = {"case_id", "filter", "changed", "value", "run", "exit_code", "actual_file",
        "expected_file", "exact_name", "content_ok", "status", "reason", "duration_ms"}
_REASONS = {
    "PASS": {"ok"},
    "FAIL": {"nonzero_exit", "wrong_name", "missing_output", "empty_output",
             "invalid_json", "json_nesting_limit", "invalid_frame_count", "invalid_frame_sequence",
             "invalid_psnr_row", "invalid_tar", "invalid_tar_tail", "unexpected_tar_member",
             "sample_mismatch"},
    "INCONCLUSIVE": {"program_not_found", "filter_unavailable", "timeout", "ambiguous_outputs",
                     "unsafe_output", "launch_failed", "workspace_retained", "unreadable_output",
                     "unknown_check", "output_too_large", "inconsistent_repeats", "control_failed",
                     "skipped_bad_control"},
    "ERROR": {"workspace_or_validation_error"},
}
_OBSERVATIONS = set().union(*_REASONS.values())
_CONTENT = {
    "tar": {"invalid_tar", "invalid_tar_tail", "unexpected_tar_member", "sample_mismatch"},
    "libvmaf": {"invalid_json", "invalid_frame_count", "invalid_frame_sequence", "json_nesting_limit"},
    "psnr": {"invalid_frame_count", "invalid_psnr_row"},
}
_VERSION = r"[0-9]{1,6}(?:\.[0-9]{1,6}){0,3}"


class InvalidDiagnostic(ValueError):
    """Fixed messages only. The caller may be inspecting an untrusted file."""


def _check(ok, message="unexpected field or value in diagnostic"):
    if not ok:
        raise InvalidDiagnostic(message)


def _number(value, low=0, high=65535):
    return type(value) is int and low <= value <= high


def _release(value):
    # A local build suffix can contain a username or internal build label.
    match = re.match(_VERSION, value or "")
    return match[0] if match else None


def _expected(profile):
    programs, values = _PROFILES[profile]
    for name, suffix in programs.items():
        for role, part in (("output_filename", "output"), ("working_directory", "cwd")):
            for stem in values:
                file = (stem if part == "output" else "report") + suffix
                key = f"{name}-{part}-{LABELS[stem]}"
                for n in (1, 2):
                    yield (key, n), (name, role, stem, file)


def validate(report: dict) -> None:
    """Check all public fields against a fixed matrix, never a path from the report."""
    try:
        _validate(report)
    except (KeyError, TypeError, AttributeError, IndexError):
        raise InvalidDiagnostic("unexpected diagnostic structure") from None


def _check_outcome(row):
    status, reason = row["status"], row["reason"]
    _check(reason in _REASONS[status])
    _check(reason != "filter_unavailable" or row["filter"] != "tar")
    if "observation" in row:
        _check(status == "INCONCLUSIVE" and row["observation"] in _OBSERVATIONS)
    if status not in ("PASS", "FAIL"):
        return
    code = row["exit_code"]
    actual, valid = row["actual_file"], row["content_ok"]
    _check(type(code) is int)
    if code != 0:
        _check(reason == "nonzero_exit" and actual is None and valid is None)
    elif actual is None:
        _check(reason == "missing_output" and valid is None)
    elif not row["exact_name"]:
        _check(reason == "wrong_name")
    elif valid is True:
        _check(reason == "ok")
    else:
        _check(valid is False and reason in _CONTENT[row["filter"]] | {"empty_output"})


def _validate(report):
    _check(isinstance(report, dict) and set(report) == _KEYS,
           "expected a diagnostic created with diagnose")
    profile = report["diagnostic_profile"]
    _check(profile in _PROFILES and _number(report["schema_version"], 1, 1),
           "unsupported diagnostic profile")
    _check(re.fullmatch(_VERSION + r"(?:(?:a|b|rc)[0-9]{1,4})?", report["pathmatrix_version"]))
    env = report["environment"]
    _check(set(env) == _ENV and env["system"] == "Windows")
    _check(all(re.fullmatch(_VERSION, env[k]) for k in ("os_version", "python")))
    _check(type(env["python_bits"]) is int and env["python_bits"] in (32, 64))
    for k in ("process_ansi_code_page", "system_ansi_code_page"):
        _check(env[k] is None or _number(env[k], 1))
    programs = report["program_versions"]
    _check(set(programs) == set(_PROFILES[profile][0]))
    _check(all(v is None or re.fullmatch(_VERSION, v) for v in programs.values()))
    expected = dict(_expected(profile))
    rows = report["results"]
    _check(isinstance(rows, list) and len(rows) == len(expected), "incomplete diagnostic matrix")
    counts = Counter()
    seen = {}
    controls = set()
    for row in rows:
        _check(isinstance(row, dict) and set(row) in (_ROW, _ROW | {"observation"}))
        _check(_number(row["run"], 1, 2))
        key = (row["case_id"], row["run"])
        _check(key in expected, "duplicate or unknown diagnostic case")
        _check(tuple(row[k] for k in ("filter", "changed", "value", "expected_file"))
               == expected.pop(key))
        actual, file = row["actual_file"], row["expected_file"]
        if actual is not None:
            _check(isinstance(actual, str) and actual != "renamed.txt"
                   and actual == _safe_name(actual, file, env["process_ansi_code_page"]))
        _check(row["exact_name"] is (actual == file))
        _check(type(row["content_ok"]) is bool or row["content_ok"] is None)
        code = row["exit_code"]
        _check(code is None or _number(code, -(2**31), 2**32-1))
        _check(_number(row["duration_ms"], 0, 2**31-1))
        status = row["status"]
        _check_outcome(row)
        if row["value"] == "report" and status == "PASS":
            controls.add((row["filter"], row["changed"], row["run"]))
        if status in ("PASS", "FAIL"):
            signature = (status, row["reason"], code, actual, row["content_ok"])
            _check(seen.setdefault(key[0], signature) == signature, "conflicting completed repeats")
        counts[status] += 1
    for row in rows:
        if row["case_id"] in seen:
            _check(row["status"] in ("PASS", "FAIL"), "partially completed repeat")
        if row["status"] in ("PASS", "FAIL"):
            _check((row["filter"], row["changed"], row["run"]) in controls,
                   "missing or failed ASCII control")
    summary = report["summary"]
    _check(set(summary) == set(_REASONS) and all(_number(summary[k]) and
           summary[k] == counts[k] for k in _REASONS), "invalid diagnostic totals")
    _check(report["status"] == next(k for k in reversed(_REASONS) if counts[k]))


def collect(preset: str) -> dict:
    """Run only a built-in scenario. Export no free-form command or machine labels."""
    _check(preset in PRESETS, "unknown diagnostic preset")
    if os.name != "nt":
        raise InvalidDiagnostic("diagnose requires Windows")
    raw = run(select_cases(load(config(preset))), 2)
    if raw["environment"]["system"] != "Windows":
        raise InvalidDiagnostic("diagnose requires Windows")
    report = {
        "schema_version": 1, "pathmatrix_version": __version__,
        "diagnostic_profile": preset + "-v1",
        "environment": {k: raw["environment"][k] for k in sorted(_ENV)},
        "program_versions": {k: _release(v) for k, v in raw["program_versions"].items()},
        "summary": raw["summary"], "status": raw["status"],
        "results": [{k: v for k, v in r.items() if k in _ROW or k == "observation"}
                    for r in raw["results"]],
    }
    for row in report["results"]:
        actual = row["actual_file"]
        if actual is not None:
            row["actual_file"] = ("<redacted>" if actual == "renamed.txt" else
                                  _safe_name(actual, row["expected_file"],
                                             report["environment"]["process_ansi_code_page"]))
    validate(report)
    return report


def describe(report):
    """Show only values previously validated by the fixed diagnostic profile."""
    env = report["environment"]
    print(f"PathMatrix {report['pathmatrix_version']} | {report['diagnostic_profile']} | "
          f"Windows {env['os_version']} | Python {env['python']} ({env['python_bits']}-bit)")
    print(f"System ACP {env['system_ansi_code_page'] or 'unknown'} | "
          f"runner ACP {env['process_ansi_code_page'] or 'unknown'}")
    for key, value in report["program_versions"].items():
        print(f"  {key} {value or 'version unavailable'}")
    print(" | ".join(f"{key} {value}" for key, value in report["summary"].items()))
    issues = Counter()
    for r in report["results"]:
        if r["status"] == "PASS":
            continue
        issues[r["reason"]] += 1
        if r["run"] == 1 and r["status"] == "FAIL":
            detail = (f"found {r['actual_file']!r}" if r["actual_file"] is not None
                      else "no output" if r["reason"] == "missing_output" else "output unchecked")
            content = {True: "valid", False: "invalid", None: "unchecked"}[r["content_ok"]]
            print(f"  {r['case_id']}  {r['reason']}  exit {r['exit_code']}  "
                  f"expected {r['expected_file']!r}  {detail}  content {content}")
    if issues:
        print("Observations: " + ", ".join(f"{k} x{n}" for k, n in sorted(issues.items())))
    if "program_not_found" in issues:
        print("Check that the requested program is available. The tool was not tested.")
    if "filter_unavailable" in issues:
        print("Check that FFmpeg provides both libvmaf and psnr.")
    if report["status"] in ("ERROR", "INCONCLUSIVE"):
        print("Cannot reliably compare this run. Check the reasons above before repeating.")
    if any(r["actual_file"] == "<redacted>" for r in report["results"]):
        print("Unexpected filenames were hidden. Exact comparison is unavailable.")
    print("No upload. Review the JSON before sharing. Send only the report if you choose.")
