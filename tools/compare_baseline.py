"""Compare an existing PathMatrix v1 FFmpeg report with the PM-01 observation."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys


BASELINE = Path(__file__).resolve().parents[1] / "docs/cases/ffmpeg-path-tests.json"
KEY = ("run", "filter", "changed", "value")
FIELDS = ("expected_file", "actual_file", "exit_code", "exact_name", "content_ok", "status")


def _index(rows, *, historical=False):
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a nonempty array of cases")
    index = {}
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"case {n} is not an object")
        key = tuple(row.get(k) for k in KEY)
        if type(key[0]) is not int or key[0] < 1 or not all(isinstance(s, str) for s in key[1:]):
            raise ValueError(f"invalid case identity at row {n}")
        if key in index:
            raise ValueError(f"duplicate case at row {n}")
        if historical:
            passed = row["exact_name"] and row["six_frame_records"] and row["exit_code"] == 0
            row = dict(row, content_ok=row["six_frame_records"], status="PASS" if passed else "FAIL")
        if not all(k in row for k in FIELDS):
            raise ValueError(f"missing result fields at row {n}")
        if (
            not isinstance(row["expected_file"], str)
            or type(row["actual_file"]) not in (str, type(None))
            or type(row["exit_code"]) not in (int, type(None))
            or type(row["exact_name"]) not in (bool, type(None))
            or type(row["content_ok"]) not in (bool, type(None))
            or row["status"] not in ("PASS", "FAIL", "INCONCLUSIVE", "ERROR")
        ):
            raise ValueError(f"invalid result fields at row {n}")
        index[key] = row
    return index


def compare(report, *, strict=False):
    """Print the observed deltas, leaving the baseline and report unchanged."""
    if not isinstance(report, dict) or type(report.get("schema_version")) is not int or report["schema_version"] != 1:
        raise ValueError("expected a PathMatrix schema_version 1 report")
    fixture = json.loads(BASELINE.read_text(encoding="utf-8-sig"))
    old = _index(fixture["main_runs"], historical=True)
    new = _index(report.get("results"))
    for title, cases in (("Historical", old), ("Current", new)):
        statuses = Counter(r["status"] for r in cases.values())
        mismatches = sum(r["actual_file"] is not None and r["exact_name"] is False for r in cases.values())
        zeros = sum(r["exit_code"] == 0 for r in cases.values())
        counts = " ".join(f"{k}={v}" for k, v in sorted(statuses.items()))
        print(f"{title}: {len(cases)} cases, {zeros} zero exits, {mismatches} misnamed files. {counts}")

    changed = 0
    for key in sorted(old.keys() | new.keys()):
        if key not in new:
            detail = "missing"
        elif key not in old:
            detail = "extra"
        else:
            before, after = old[key], new[key]
            detail = ", ".join(
                f"{k} {before[k]!r} -> {after[k]!r}" for k in FIELDS if before[k] != after[k]
            )
            if not detail:
                continue
            changed += 1
        print(f"  {key!r}  {detail}")
    missing, extra = len(old.keys() - new.keys()), len(new.keys() - old.keys())
    print(f"Changed: {changed}, missing: {missing}, extra: {extra}")
    if missing or extra or any(r["status"] in ("ERROR", "INCONCLUSIVE") for r in new.values()):
        return 2
    return int(strict and changed > 0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="result of the full two-repeat FFmpeg matrix")
    parser.add_argument("--strict", action="store_true", help="exit 1 for any change, including fixes")
    args = parser.parse_args(argv)
    try:
        report = json.loads(args.report.read_text(encoding="utf-8-sig"))
        return compare(report, strict=args.strict)
    except (OSError, ValueError, KeyError) as exc:
        print(f"Cannot compare reports: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    # Legacy Windows consoles and pipes may not be able to encode every test name.
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
