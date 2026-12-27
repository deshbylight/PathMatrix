"""Compare saved v1 observations without executing a scenario or echoing private data."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import stat
import sys

from .runner import LABELS
from .diagnostics import InvalidDiagnostic, _REASONS, describe, validate

_LIMIT = 8 * 1024 * 1024
_ROLES = {"output_filename": "output", "working_directory": "cwd"}
_FIELDS = ("status", "reason", "exit_code", "actual_file", "exact_name", "content_ok")
_PUBLIC = {"tar", "libvmaf", "psnr", "healthy", "renamed", "missing", "corrupt", "acp-probe"}
_NUMERIC = ("python_bits", "system_ansi_code_page", "process_ansi_code_page", "probe_ansi_code_page")


class _Invalid(ValueError):
    """Only fixed messages may be displayed to the caller."""


def _require(condition, message="invalid v1 report"):
    if not condition:
        raise _Invalid(message)


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs), "duplicate JSON key")
    return result


def _invalid_constant(_):
    raise _Invalid("invalid JSON number")


def _read(path: Path):
    info = path.stat()
    _require(stat.S_ISREG(info.st_mode) and info.st_size <= _LIMIT,
             "expected a regular file of at most 8 MiB")
    with path.open("rb") as stream:
        data = stream.read(_LIMIT + 1)
    _require(len(data) <= _LIMIT, "report exceeds 8 MiB")
    report = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique,
                        parse_constant=_invalid_constant)
    _require(isinstance(report, dict) and type(report.get("schema_version")) is int
             and report["schema_version"] == 1, "expected schema_version 1")
    _require(isinstance(report["pathmatrix_version"], str) and report["pathmatrix_version"])
    env, versions = report["environment"], report["program_versions"]
    _require(isinstance(env, dict) and "system_ansi_code_page" in env)
    _require(all(isinstance(env[k], str) and env[k] for k in ("system", "os_version", "python")))
    for key in _NUMERIC:
        if env.get(key) is not None:
            _require(type(env[key]) is int and 0 < env[key] <= 65535)
    _require(isinstance(versions, dict)
             and all(v is None or isinstance(v, str) for v in versions.values()))
    if "diagnostic_profile" in report:
        validate(report)
    return report


def _key(row):
    name, role, stem, run = (row[k] for k in ("filter", "changed", "value", "run"))
    _require(type(run) is int and 1 <= run <= 20 and isinstance(name, str) and name)
    _require(stem in LABELS and not name.startswith("scenario-"), "unknown or redacted case")
    _require(row["case_id"] == f"{name}-{_ROLES[role]}-{LABELS[stem]}")
    return name, role, stem, run


def _validate_outcome(row):
    expected, actual = row["expected_file"], row["actual_file"]
    _require("<redacted>" not in (expected, actual), "redacted filename")
    _require(isinstance(expected, str) and expected
             and (actual is None or isinstance(actual, str) and actual))
    _require(type(row["duration_ms"]) is int and row["duration_ms"] >= 0)
    _require(row["status"] in ("PASS", "FAIL"), "inconclusive or errored case")
    _require(type(row["exit_code"]) is int and row["exact_name"] is (actual == expected))
    valid, reason = row["content_ok"], row["reason"]
    _require(type(valid) is bool or valid is None)
    _require(isinstance(reason, str) and reason)
    if row["exit_code"] != 0:
        _require(reason == "nonzero_exit" and actual is None and valid is None)
    elif actual is None:
        _require(reason == "missing_output" and valid is None)
    elif actual != expected:
        _require(reason == "wrong_name")
    elif valid is True:
        _require(reason == "ok")
    else:
        _require(valid is False and reason not in ("ok", "wrong_name", "missing_output", "nonzero_exit"))
    _require((row["status"] == "PASS") == (reason == "ok"))


def _index(report, *, stable=False):
    _require(report["status"] in ("PASS", "FAIL"), "inconclusive or errored report")
    demo = report.get("mode") == "demo"
    _require(demo or "mode" not in report)
    rows = report["results"]
    _require(isinstance(rows, list) and rows, "empty or invalid results")
    index = {}
    counts = Counter()
    for row in rows:
        _require(isinstance(row, dict))
        key = _key(row)
        _require(key not in index, "duplicate case")
        _validate_outcome(row)
        if demo:
            _require(row["matched"] is True and row["expected_reason"] == row["reason"])
        index[key] = row
        counts[row["status"]] += 1
    _require(set(report["program_versions"]) == {key[0] for key in index})
    repeats = max(key[3] for key in index)
    for name, role, stem, run in index:
        control = index.get((name, role, "report", run))
        _require(control and control["status"] == "PASS", "missing or failed ASCII control")
        _require(all((name, role, stem, n) in index for n in range(1, repeats + 1)),
                 "incomplete repetitions")
        if stable and run > 1:
            first = index[name, role, stem, 1]
            row = index[name, role, stem, run]
            _require(all(first[k] == row[k] for k in ("expected_file", *_FIELDS)),
                     "conflicting completed repeats")
    summary = report["summary"]
    _require(isinstance(summary, dict) and all(type(summary[k]) is int and summary[k] == counts[k]
             for k in ("PASS", "FAIL", "INCONCLUSIVE", "ERROR")), "invalid summary counts")
    _require(report["status"] == ("FAIL" if counts["FAIL"] and not demo else "PASS"))
    return index


def _metadata(left, right):
    changes = []
    for key in ("pathmatrix_version", "program_versions"):
        if left[key] != right[key]:
            changes.append(key)
    a, b = left["environment"], right["environment"]
    known = ("system", "os_version", "python", *_NUMERIC)
    for key in known:
        if a.get(key) != b.get(key):
            detail = f" ({a.get(key) or 'n/a'} -> {b.get(key) or 'n/a'})" if key in _NUMERIC else ""
            changes.append(key + detail)
    if any(a.get(k) != b.get(k) for k in (a.keys() | b.keys()) - set(known)):
        changes.append("other environment fields")
    print("Metadata changes: " + (", ".join(changes) or "none"))


def review_file(path: Path) -> int:
    """Inspect only a diagnostic produced with the fixed built-in matrix."""
    try:
        report = _read(path)
        _require("diagnostic_profile" in report, "review expects a report from diagnose")
        if report["status"] in ("PASS", "FAIL") and not any(
                r["actual_file"] == "<redacted>" for r in report["results"]):
            _index(report)
    except (InvalidDiagnostic, _Invalid) as exc:
        print(f"Cannot review: {exc}.", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, RecursionError, OverflowError):
        print("Cannot review: unreadable or malformed report.", file=sys.stderr)
        return 2
    print("Diagnostic fields checked. This does not verify who produced the report.")
    describe(report)
    return 0


def _observation(row):
    status, reason = row["status"], row["reason"]
    _require(status in ("PASS", "FAIL"), "inconclusive or errored case")
    # Older, non-diagnostic reports can contain free-form content-check reasons.
    return {"status": status, "reason": reason if reason in _REASONS[status] else "other",
            "exit_code": row["exit_code"]}


def diff_rows(old: list[dict], new: list[dict]) -> tuple[dict, list[dict]]:
    """Diff validated rows in matching order. Callers supply safe case IDs.

    Compare raw observations so changed failure details remain detectable, but
    do not serialize filenames. Each repetition is counted independently.
    """
    _require(old and len(old) == len(new), "different or empty case sets")
    rows = []
    counts = Counter()
    for a, b in zip(old, new):
        _require((a["case_id"], a["run"]) == (b["case_id"], b["run"]),
                 "misaligned cases")
        before, after = _observation(a), _observation(b)
        fields = [k for k in _FIELDS if a[k] != b[k]]
        if before["status"] != after["status"]:
            outcome = "regression" if after["status"] == "FAIL" else "fix"
        elif before["status"] == "FAIL":
            outcome = "changed_failure" if fields else "existing_failure"
        else:
            outcome = "pass"
        counts[outcome] += 1
        rows.append({"case_id": a["case_id"], "run": a["run"], "outcome": outcome,
                     "before": before, "after": after, "changed_fields": fields})
    summary = {"total": len(rows), "unchanged_passes": counts["pass"],
               "existing_failures": counts["existing_failure"],
               "changed_failures": counts["changed_failure"],
               "fixes": counts["fix"], "regressions": counts["regression"],
               "changed": counts["regression"] + counts["fix"] + counts["changed_failure"]}
    return summary, rows


def _ordered(index, keys):
    """Do not echo arbitrary filter names from a saved report."""
    aliases = {}
    rows = []
    for key in keys:
        row = index[key]
        if key[0] not in _PUBLIC:
            alias = aliases.setdefault(key[:3], f"custom-{len(aliases) + 1}")
            row = {**row, "case_id": alias}
        rows.append(row)
    return rows


def compare_files(before: Path, after: Path, *, fail_on: str = "change",
                  json_output: bool = False) -> int:
    """Return 1 for the selected policy, 2 for invalid inputs and 0 otherwise."""
    error = None
    try:
        _require(fail_on in ("change", "regression"), "invalid comparison policy")
        left, right = _read(before), _read(after)
        stable = fail_on == "regression"
        old, new = _index(left, stable=stable), _index(right, stable=stable)
        _require(left.get("mode") == right.get("mode"), "different report modes")
        _require(old.keys() == new.keys(), "different case sets or repeat counts")
        _require(all(row["expected_file"] == new[k]["expected_file"] for k, row in old.items()),
                 "different expected filenames")
        keys = sorted(old)
        summary, rows = diff_rows(_ordered(old, keys), _ordered(new, keys))
    except (InvalidDiagnostic, _Invalid) as exc:
        error = str(exc)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, OverflowError):
        error = "unreadable or malformed v1 report"
    if error:
        status, code, summary, rows = "INCONCLUSIVE", 2, None, []
    else:
        blocked = summary["regressions" if stable else "changed"] > 0
        status, code = ("FAIL", 1) if blocked else ("PASS", 0)
    if json_output:
        result = {"schema_version": 1, "mode": "compare", "status": status,
                  "fail_on": fail_on if fail_on in ("change", "regression") else None,
                  "summary": summary, "results": rows}
        if error:
            result["error"] = error
        print(json.dumps(result, separators=(",", ":")))
        return code
    if error:
        print(f"Cannot compare: {error}.", file=sys.stderr)
        return 2

    _metadata(left, right)
    diagnostics = "diagnostic_profile" in left and "diagnostic_profile" in right
    if diagnostics:
        for label, item in (("Before", left), ("After", right)):
            env = item["environment"]
            tools = ", ".join(f"{name} {version or 'unknown'}"
                              for name, version in item["program_versions"].items())
            print(f"{label}: Windows {env['os_version']}, Python {env['python']} "
                  f"({env['python_bits']}-bit), system ACP {env['system_ansi_code_page']}, "
                  f"runner ACP {env['process_ansi_code_page']}, {tools}")
    changed = summary["changed"]
    shown = 0
    for key, row in zip(keys, rows):
        fields = row["changed_fields"]
        if not fields:
            continue
        if shown == 20:
            break
        shown += 1
        a, b = old[key], new[key]
        label = a["case_id"] if key[0] in _PUBLIC else "custom case"
        print(f"  #{key[3]} {label}  {a['status']} -> {b['status']}  ({', '.join(fields)})")
        if diagnostics:
            print(f"    {a['reason']} -> {b['reason']}, expected {a['expected_file']!r}, "
                  f"found {a['actual_file']!r} -> {b['actual_file']!r}")
    if changed > 20:
        print(f"  ... {changed - 20} more changes")
    print(f"Failed cases: {left['summary']['FAIL']} -> {right['summary']['FAIL']}")
    print(f"Compared: {len(old)}, changed: {changed}, FAIL -> PASS: {summary['fixes']}, "
          f"PASS -> FAIL: {summary['regressions']}")
    if stable:
        print(f"Regression check: {status}, existing failures: {summary['existing_failures']}, "
              f"changed failures: {summary['changed_failures']}")
    return code
