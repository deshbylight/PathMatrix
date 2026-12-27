"""Run one trusted case matrix against two explicit executables, on this host."""
from __future__ import annotations

from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path

from . import __version__
from .compare import diff_rows
from .diagnostics import PRESETS, _release
from .runner import Case, resolve, run, select_cases
from .scenario import config, load


def _file_version(path: Path) -> str | None:
    """Read the fixed numeric Windows file version. Never run a custom --version."""
    if os.name != "nt":
        return None
    import ctypes as c
    try:
        version = c.WinDLL("version.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
        size = version.GetFileVersionInfoSizeW(str(path), None)
        if not 0 < size <= 4 * 1024 * 1024:
            return None
        data = c.create_string_buffer(size)
        if not version.GetFileVersionInfoW(str(path), 0, size, data):
            return None
        info = c.POINTER(c.c_uint32)()
        length = c.c_uint()
        if not version.VerQueryValueW(data, "\\", c.byref(info), c.byref(length)):
            return None
        if length.value < 16 or not info or info[0] != 0xFEEF04BD:
            return None
        high, low = info[2], info[3]
        return f"{high >> 16}.{high & 65535}.{low >> 16}.{low & 65535}"
    except OSError:
        return None


def _identity(path: Path) -> dict:
    # Hash the executable only. DLLs, filters and configuration can still differ.
    resolved = resolve(str(path))
    if (not path.is_file() or not resolved or not path.samefile(resolved)
            or (os.name == "nt" and path.suffix.lower() != ".exe")):
        raise ValueError("expected an executable file")
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return {"sha256": digest, "file_version": _file_version(path), "version": None}


def _matrix(scenario: str, selected: str | None):
    specs = load(config(scenario))
    aliases = {s.name: f"scenario-{i}" for i, s in enumerate(specs, 1)}
    if scenario not in PRESETS and selected and selected.startswith("scenario-"):
        # Accept safe report IDs as input as well as IDs shown by plan.
        original = {c.case_id for c in select_cases(specs)}
        for name, alias in aliases.items():
            if selected.startswith(alias + "-"):
                translated = name + selected[len(alias):]
                if translated != selected and selected in original and translated in original:
                    raise ValueError("ambiguous case ID: rename the conflicting scenario")
                if translated in original:
                    selected = translated
                break
    cases = select_cases(specs, selected)
    if len({c.spec.program for c in cases}) != 1:
        raise ValueError("select one program with --case or split the scenario file")
    if scenario not in PRESETS:
        # Keep the index in the TOML even for a single selected case. Only the
        # runner-generated suffix (role + known stem label or slot number) survives.
        cases = [replace(c, case_id=aliases[c.spec.name] + c.case_id[len(c.spec.name):])
                 for c in cases]
    return cases


def _test(cases: list[Case], path: Path, repeat: int) -> dict:
    bound = [replace(case, spec=replace(case.spec, program=str(path))) for case in cases]
    return run(bound, repeat, show_retained=False)


def _problem(result: dict, reason: str) -> dict:
    result.update(status="INCONCLUSIVE", error=reason, summary=None, results=[])
    return result


def _check(args, result: dict) -> dict:
    if not 1 <= args.repeat <= 20:
        raise ValueError("--repeat must be between 1 and 20")
    cases = _matrix(args.config, args.case)
    paths = {"baseline": args.baseline.absolute(), "candidate": args.candidate.absolute()}
    # Preflight both paths before starting either build. Never substitute PATH.
    for side, path in paths.items():
        try:
            result[side] = _identity(path)
        except (OSError, ValueError):
            return _problem(result, f"{side} executable unavailable")
    result["same_binary"] = result["baseline"]["sha256"] == result["candidate"]["sha256"]
    result["repeat"] = args.repeat
    runs = {}
    problems = []
    for side, path in paths.items():
        report = runs[side] = _test(cases, path, args.repeat)
        result[side]["version"] = _release(next(iter(report["program_versions"].values())))
        result[side]["summary"] = report["summary"]
        for row in report["results"]:
            if row["status"] not in ("PASS", "FAIL"):
                problems.append({"side": side, "case_id": row["case_id"], "run": row["run"],
                                 "reason": row["reason"]})
    before, after = runs["baseline"], runs["candidate"]
    env = before["environment"]
    result["environment"] = {k: env[k] for k in ("system", "python", "python_bits",
                                                 "system_ansi_code_page", "process_ansi_code_page")}
    if os.name == "nt":
        result["environment"]["os_version"] = env["os_version"]
    if problems:
        result["problems"] = problems
        return _problem(result, "at least one observation was unreliable")
    if env != after["environment"]:
        return _problem(result, "environment changed during comparison")
    for side, path in paths.items():
        if _identity(path)["sha256"] != result[side]["sha256"]:
            return _problem(result, f"{side} executable changed during comparison")
    summary, rows = diff_rows(before["results"], after["results"])
    result.update(status="FAIL" if summary["regressions"] else "PASS",
                  summary=summary, results=rows)
    return result


def _show(result: dict) -> None:
    for side in ("baseline", "candidate"):
        if side in result:
            build = result[side]
            version = build["version"] or build["file_version"] or "version unknown"
            print(f"{side.capitalize()}: {version}  sha256 {build['sha256'][:12]}")
    if result.get("same_binary"):
        print("Same executable bytes on both sides. Dependencies may differ.")
    if result["status"] == "INCONCLUSIVE":
        print(f"INCONCLUSIVE: {result['error']}")
        for p in result.get("problems", [])[:8]:
            print(f"  {p['side']} #{p['run']} {p['case_id']}  {p['reason']}")
        return
    changes = [r for r in result["results"] if r["changed_fields"]]
    changes.sort(key=lambda r: r["outcome"] != "regression")
    for r in changes[:20]:
        print(f"  {r['outcome']} #{r['run']} {r['case_id']}  "
              f"{r['before']['reason']} -> {r['after']['reason']}")
    if len(changes) > 20:
        print(f"  ... {len(changes) - 20} more changes")
    s = result["summary"]
    print(f"Compared: {s['total']} | regressions: {s['regressions']} | fixes: {s['fixes']} | "
          f"existing failures: {s['existing_failures']} | changed failures: {s['changed_failures']}")
    print("FAIL: new failures detected." if s["regressions"] else "PASS: no new failures.")


def validate_destination(dest: Path) -> None:
    reserved = os.path.isreserved(dest) if hasattr(os.path, "isreserved") else dest.is_reserved()
    if (reserved or dest.suffix.lower() != ".json" or dest.is_symlink()
            or dest.exists() or not dest.parent.is_dir()):
        raise ValueError("use a new .json file in an existing directory")


def check_command(args) -> int:
    result = {"schema_version": 1, "pathmatrix_version": __version__,
              "mode": "check", "fail_on": "regression"}
    dest = None
    try:
        if args.report is not None:
            validate_destination(args.report)
            dest = args.report
        _check(args, result)
    except ValueError as exc:
        _problem(result, str(exc))
    except OSError:
        _problem(result, "local I/O failed during comparison")
    if dest is not None:
        try:
            with dest.open("x", encoding="utf-8", newline="\n") as f:
                json.dump(result, f, separators=(",", ":"), allow_nan=False)
                f.write("\n")
        except OSError:
            _problem(result, "could not save comparison report")
    if args.json:
        print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    else:
        _show(result)
    return {"PASS": 0, "FAIL": 1}.get(result["status"], 2)
