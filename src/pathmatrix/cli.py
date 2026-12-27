"""PathMatrix command-line interface."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .check import check_command
from .compare import compare_files, review_file
from .diagnostics import PRESETS, collect, describe
from .runner import LABELS, resolve, run, select_cases
from .scenario import Scenario, config, load

# A child process, not a mock of the comparator. All cases exit successfully.
_DEMO = r"""
from pathlib import Path
import sys
mode, name = sys.argv[1:]
if name == 'report.txt':
    mode = 'healthy'
if mode != 'missing':
    Path('renamed.txt' if mode == 'renamed' else name).write_bytes(
        b'broken' if mode == 'corrupt' else b'PathMatrix sample\n'
    )
"""
_EXPECTED = {"healthy": "ok", "renamed": "wrong_name", "missing": "missing_output",
             "corrupt": "sample_mismatch"}


def demo() -> dict:
    specs = [Scenario(mode, sys.executable, ("-I", "-B", "-c", _DEMO, mode, "{output}"),
                      ".txt", "sample", ("report", "отчёт"), 10) for mode in _EXPECTED]
    report = run([c for c in select_cases(specs) if c.changed == "output_filename"], 1)
    for result in report["results"]:
        expected = "ok" if result["value"] == "report" else _EXPECTED[result["filter"]]
        result["expected_reason"] = expected
        result["matched"] = (result["exit_code"] == 0 and result["reason"] == expected
                             and result["status"] == ("PASS" if expected == "ok" else "FAIL"))
    report["mode"] = "demo"
    report["status"] = "PASS" if all(r["matched"] for r in report["results"]) else "ERROR"
    return report


def public_report(report: dict) -> dict:
    """Keep local commands, custom identifiers and user filenames out of exports."""
    known = {"libvmaf": ".json", "psnr": ".log", "tar": ".tar", "acp-probe": ".txt",
             **{mode: ".txt" for mode in _EXPECTED}}
    aliases = {key: key if key in known else f"scenario-{i}"
               for i, key in enumerate(report["program_versions"], 1)}
    versions = {aliases[k]: v for k, v in report["program_versions"].items()}
    records = []
    for source in report["results"]:
        r = source.copy()
        name = r["filter"]
        r["filter"] = aliases[name]
        r["case_id"] = r["filter"] + r["case_id"][len(name):]
        stem = r["value"] if r["changed"] == "output_filename" else "report"
        if (r["value"] not in LABELS or name not in known
                or r["expected_file"] != stem + known[name]):
            if r["value"] not in LABELS:
                r["value"] = "<custom>"
            for key in ("expected_file", "actual_file"):
                if r[key] is not None:
                    r[key] = "<redacted>"
        records.append(r)
    return {**report, "results": records, "program_versions": versions}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pathmatrix",
                                     description="Verify output filenames and file contents on Windows.")
    parser.add_argument("--version", action="version", version=f"PathMatrix {__version__}")
    commands = parser.add_subparsers(dest="action", required=True)
    comparison = commands.add_parser("compare", help="compare two saved v1 reports offline")
    comparison.add_argument("before", type=Path)
    comparison.add_argument("after", type=Path)
    comparison.add_argument("--fail-on", choices=("change", "regression"), default="change",
                            help="exit 1 for any change (default) or only PASS to FAIL")
    comparison.add_argument("--json", action="store_true", help="print a machine-readable diff")
    check = commands.add_parser("check", help="run one matrix against two trusted builds and fail on regressions")
    check.add_argument("config", metavar="SCENARIO", help="ffmpeg, tar, or trusted file.toml")
    check.add_argument("--baseline", type=Path, required=True, help="path to the reference executable")
    check.add_argument("--candidate", type=Path, required=True, help="path to the build under test")
    check.add_argument("--case", help="run this case and its matching ASCII control")
    check.add_argument("--repeat", type=int, default=2, help="1 to 20 repetitions per build (default 2)")
    check.add_argument("--report", metavar="NEW.json", type=Path, help="write the sanitized diff to a new file")
    check.add_argument("--json", action="store_true", help="print only the machine-readable diff on stdout")
    diagnostic = commands.add_parser("diagnose", help="run a fixed Windows check twice and save a local JSON report")
    diagnostic.add_argument("preset", choices=PRESETS, nargs="?", default="tar")
    diagnostic.add_argument("--report", metavar="NEW.json", type=Path,
                            help="new report file, default pathmatrix-PRESET.json")
    review = commands.add_parser("review", help="check the fields of a diagnostic and show its contents offline")
    review.add_argument("file", type=Path)
    for cmd, help_text in [
        ("demo", "run an offline self-test with three intentionally broken outputs"),
        ("plan", "preview the matrix without running any programs"),
        ("run", "run a trusted local TOML file or a bundled preset"),
        ("replay", "repeat a single case with its ASCII control"),
    ]:
        sub = commands.add_parser(cmd, help=help_text)
        if cmd != "demo":
            sub.add_argument("config", metavar="SCENARIO", help="ffmpeg, tar, or trusted file.toml")
            sub.add_argument("--case", required=cmd == "replay", help="case ID from plan")
            sub.add_argument("--repeat", type=int, default=1, help="1 to 20 repetitions")
        if cmd != "plan":
            sub.add_argument("--report", metavar="PATH", type=Path,
                             help="write a NEW UTF-8 JSON report, refusing existing files")
    return parser


def _show(report: dict) -> None:
    is_demo = report.get("mode") == "demo"
    if is_demo:
        print("Self-test: 3 intentionally broken outputs. The detector must catch all 3.")
    else:
        env = report["environment"]
        print(f"PathMatrix {__version__} | {env['system']} {env['os_version']} | "
              f"Python {env['python']} ({env['python_bits']}-bit) | "
              f"system ACP {env['system_ansi_code_page'] or 'n/a'} | "
              f"runner ACP {env['process_ansi_code_page'] or 'n/a'}")
        for label, version in report["program_versions"].items():
            print(f"  {label}: {version or 'version unavailable'}")
    for row in report["results"]:
        status = row["status"]
        if is_demo and row["value"] == "report" and row["matched"]:
            continue
        if is_demo and row["matched"] and status == "FAIL":
            status = "DETECTED"
        print(f"{status:12} #{row['run']} {row['case_id']}  {row['reason']}")
        if row["reason"] == "wrong_name":
            print(f"  expected {row['expected_file']!r}  found {row['actual_file']!r}"
                  f"  exit {row['exit_code']}  valid content: {row['content_ok']}")
    if is_demo:
        print(f"Self-test {report['status']}: "
              f"{sum(r['matched'] for r in report['results'])}/{len(report['results'])} checks matched.")
    else:
        print(" | ".join(f"{key} {count}" for key, count in report["summary"].items()))
        first = next((r for r in report["results"] if r["status"] == "FAIL"), None)
        if first:
            print("Replay with the same scenario and --case " + first["case_id"])


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            # Windows pipes can default to an ANSI encoding even with a UTF-8 reader.
            if stream.isatty():
                stream.reconfigure(errors="backslashreplace")
            else:
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = _parser().parse_args(argv)
    try:
        if args.action == "compare":
            return compare_files(args.before, args.after, fail_on=args.fail_on, json_output=args.json)
        if args.action == "check":
            return check_command(args)
        if args.action == "review":
            return review_file(args.file)
        if args.action == "diagnose":
            args.report = args.report or Path(f"pathmatrix-{args.preset}.json")
            reserved = (os.path.isreserved(args.report) if hasattr(os.path, "isreserved")
                        else args.report.is_reserved())
            if args.report.suffix.lower() != ".json" or reserved:
                raise ValueError("use a new .json file for the diagnostic")
        if args.action != "plan" and args.report and (args.report.exists() or args.report.is_symlink()):
            raise ValueError("report already exists. Choose a new file with --report NEW.json")
        if args.action == "diagnose":
            report = collect(args.preset)
            data = json.dumps(report, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            with args.report.open("x", encoding="utf-8", newline="\n") as f:
                f.write(data + "\n")
            print(f"Saved {args.report.name!r}. Check it locally with the review command.")
            describe(report)
            return {"PASS": 0, "FAIL": 1}.get(report["status"], 2)
        if args.action == "demo":
            report = demo()
        else:
            if not 1 <= args.repeat <= 20:
                raise ValueError("--repeat must be between 1 and 20")
            specs = load(config(args.config))
            cases = select_cases(specs, args.case)
            if args.action == "plan":
                print(f"{len(cases)} cases x {args.repeat} = {len(cases)*args.repeat} planned runs")
                for spec in specs:
                    if any(c.spec == spec for c in cases):
                        exe = resolve(spec.program) or "[program not found]"
                        print(f"{spec.name}: {exe}  check={spec.check}  timeout={spec.timeout}s")
                        print("  argv:", json.dumps(spec.args, ensure_ascii=False))
                for c in cases:
                    print(f"{c.case_id:35} cwd={c.directory!r}  output={c.filename!r}")
                return 0
            report = run(cases, args.repeat)
        _show(report)
        if args.report:
            with args.report.open("x", encoding="utf-8", newline="\n") as f:
                json.dump(public_report(report), f, ensure_ascii=False, indent=2)
                f.write("\n")
            print("Report saved.")
        return {"PASS": 0, "FAIL": 1}.get(report["status"], 2)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ERROR: local I/O failed ({type(exc).__name__})", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
