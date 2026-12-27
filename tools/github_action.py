"""GitHub Actions adapter. Import this action's source, never the caller's checkout."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys

if sys.version_info < (3, 11):
    sys.exit("PathMatrix requires Python 3.11 or newer on PATH.")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pathmatrix.cli import main as cli
from pathmatrix.check import validate_destination

COUNTS = ("total", "regressions", "fixes", "existing_failures", "changed_failures")


def compare(env):
    scenario, old, new, case, repeats, before, after = (
        env.get("PM_" + name, "")
        for name in ("SCENARIO", "BASELINE", "CANDIDATE", "CASE", "REPEAT", "BEFORE", "AFTER")
    )
    if before or after:
        if not (before and after) or any((scenario, old, new, case, repeats)):
            raise ValueError("Provide both report inputs and omit all live inputs.")
        args = ["compare", "--fail-on=regression", "--json", "--", before, after]
    else:
        if not (scenario and old and new):
            raise ValueError("Provide scenario, baseline and candidate or two saved reports.")
        if repeats and (not repeats.isascii() or not repeats.isdecimal() or len(repeats) > 2):
            raise ValueError("repeat must be an integer from 1 to 20.")
        args = ["check", "--json", "--baseline=" + old, "--candidate=" + new,
                "--repeat=" + (repeats or "2")]
        if case:
            args.append("--case=" + case)
        args.extend(["--", scenario])
    output = io.StringIO()
    with redirect_stdout(output):
        code = cli(args)
    return code, json.loads(output.getvalue())


def main():
    written = False
    try:
        name = os.environ.get("PM_REPORT")
        dest = Path(name) if name else None
        if dest:
            validate_destination(dest)
        code, result = compare(os.environ)
        if dest:
            with dest.open("x", encoding="utf-8", newline="\n") as f:
                json.dump(result, f, separators=(",", ":"), allow_nan=False)
                f.write("\n")
            written = True
    except (ValueError, OSError) as exc:
        # Never echo exception text from OS calls, arbitrary input or the command line.
        reason = str(exc) if type(exc) is ValueError else "Could not read inputs or write a new report."
        result = {"status": "INCONCLUSIVE", "summary": None, "error": reason}
        code = 2
    status = result["status"]
    summary = result["summary"] or {}
    fields = {"status": status, "exit-code": code, "report-written": str(written).lower()}
    fields.update({key.replace("_", "-"): summary.get(key, "") for key in COUNTS})
    if summary:
        detail = " · ".join(f"{key.replace('_', ' ').capitalize()} {summary[key]}" for key in COUNTS)
    else:
        detail = result["error"]
    print(f"PathMatrix {status} | {detail}")
    if summary.get("regressions"):
        failures = [r for r in result["results"] if r["outcome"] == "regression"]
        for row in failures[:20]:
            print(f"  #{row['run']} {row['case_id']}  {row['before']['reason']} -> {row['after']['reason']}")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8", newline="\n") as out:
        for key, value in fields.items():
            print(f"{key}={value}", file=out)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8", newline="\n") as out:
        print(f"### PathMatrix · {status}\n\n{detail}\n", file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
