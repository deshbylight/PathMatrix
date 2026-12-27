"""Execute trusted scenarios. Reports contain only synthetic names and bounded metadata."""
from __future__ import annotations

import ctypes
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .checks import validate
from .scenario import Scenario
from .workspace import Workspace, regular

ROLES = ("output_filename", "working_directory")
LABELS = {
    "report": "ascii", "my report": "space", "café": "accent",
    "отчёт": "cyrillic", "你好": "cjk", "test_🎬": "emoji", "Ā": "macron",
}
OPTIONS = {"stdin": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
           "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


@dataclass(frozen=True)
class Case:
    spec: Scenario
    changed: str
    value: str
    case_id: str

    @property
    def filename(self) -> str:
        return (self.value if self.changed == ROLES[0] else "report") + self.spec.suffix

    @property
    def directory(self) -> str:
        return self.value if self.changed == ROLES[1] else "wd"


def select_cases(specs: list[Scenario], selected: str | None = None) -> list[Case]:
    cases = []
    for spec in specs:
        for role, short in zip(ROLES, ("output", "cwd")):
            for index, value in enumerate(spec.values):
                label = LABELS.get(value, f"case{index+1}")
                cases.append(Case(spec, role, value, f"{spec.name}-{short}-{label}"))
    if not selected:
        return cases
    if selected.startswith("vmaf-") and all(c.case_id != selected for c in cases):
        selected = "lib" + selected
    chosen = next((c for c in cases if c.case_id == selected), None)
    if not chosen:
        raise ValueError("unknown case ID; use plan to list cases")
    return [c for c in cases if c.spec == chosen.spec and c.changed == chosen.changed
            and (c.value == "report" or c == chosen)]


def resolve(program: str) -> str | None:
    if os.name == "nt" and program.lower() in ("tar", "tar.exe"):
        program = str(Path(os.environ["SystemRoot"]) / "System32" / "tar.exe")
    if os.path.dirname(program):
        path = shutil.which(os.path.abspath(program))
    else:
        # Do not let an exe beside a downloaded scenario shadow a PATH entry.
        dirs = (d for d in os.get_exec_path() if os.path.isabs(d))
        path = next((p for d in dirs if (p := shutil.which(os.path.join(d, program)))), None)
    if not path or (os.name == "nt" and Path(path).suffix.lower() != ".exe"):
        return None
    return os.path.abspath(path)


def _probe(program: str, kind: str) -> tuple[str | None, set[str] | None]:
    """Only call version/filter probes for known binaries, never guess custom CLI flags."""
    name = Path(program).stem.lower()
    if name not in ("ffmpeg", "tar", "bsdtar"):
        return None, None
    ffmpeg = name == "ffmpeg"
    version = None
    try:
        p = subprocess.run([program, "-version" if ffmpeg else "--version"],
                           timeout=8, stdout=subprocess.PIPE, **OPTIONS)
        match = re.search(rb"\b(?:ffmpeg version|bsdtar|tar \(GNU tar\))\s+([0-9][a-zA-Z0-9_.+-]{0,64})",
                          p.stdout[:300])
        if match:
            version = match[1].decode("ascii")
        if ffmpeg and kind in ("vmaf", "psnr"):
            p = subprocess.run([program, "-hide_banner", "-filters"],
                               timeout=8, stdout=subprocess.PIPE, **OPTIONS)
            if p.returncode == 0:
                return version, {line.split()[1].decode("ascii", "ignore")
                                 for line in p.stdout.splitlines() if len(line.split()) >= 2}
    except (OSError, subprocess.SubprocessError):
        pass
    return version, None


def _safe_name(actual: str, expected: str, acp: int | None) -> str:
    # Never export arbitrary output directory listings or command diagnostics.
    normalized = unicodedata.normalize("NFD", expected)
    folded = "".join(c for c in normalized if not unicodedata.combining(c))
    if actual in (expected, folded, normalized, "renamed.txt"):
        return actual
    for cp in [acp, 1251, 1252, 936, 932, 949, 950]:
        if cp:
            try:
                if expected.encode().decode(f"cp{cp}") == actual:
                    return actual
            except (UnicodeError, LookupError):
                continue
    return "<redacted>"


def _set(row: dict, status: str, reason: str) -> None:
    row.update(status=status, reason=reason)


def _inspect(folder: Workspace, case: Case, row: dict, acp: int | None) -> None:
    files = folder.outputs()
    if len(files) > 1:
        _set(row, "INCONCLUSIVE", "ambiguous_outputs")
        return
    if not files:
        _set(row, "FAIL", "missing_output")
        return
    path = files[0]
    if not regular(path.lstat()):
        _set(row, "INCONCLUSIVE", "unsafe_output")
        return
    reason = validate(path, case.spec.check)
    unknown = reason in ("unreadable_output", "output_too_large", "unknown_check")
    row.update(actual_file=_safe_name(path.name, case.filename, acp),
               exact_name=path.name == case.filename, content_ok=None if unknown else reason is None)
    if not row["exact_name"]:
        _set(row, "FAIL", "wrong_name")
    elif unknown:
        _set(row, "INCONCLUSIVE", reason)
    elif reason:
        _set(row, "FAIL", reason)
    else:
        _set(row, "PASS", "ok")


def _execute(exe: str, case: Case, row: dict, acp: int | None, *, show_retained=True) -> None:
    args = [arg.replace("{output}", case.filename) for arg in case.spec.args]
    folder = Workspace()
    keep = False
    try:
        cwd = folder.prepare(case.directory, case.spec.fixture)
        try:
            proc = subprocess.run([exe, *args], cwd=cwd, timeout=case.spec.timeout,
                                  stdout=subprocess.DEVNULL, shell=False, **OPTIONS)
        except subprocess.TimeoutExpired:
            keep = True  # a descendant may still own handles
            _set(row, "INCONCLUSIVE", "timeout")
            return
        except OSError:
            _set(row, "INCONCLUSIVE", "launch_failed")
            return
        row["exit_code"] = proc.returncode
        if proc.returncode:
            _set(row, "FAIL", "nonzero_exit")
            return
        _inspect(folder, case, row, acp)
    except KeyboardInterrupt:
        keep = True
        raise
    finally:
        if keep or not folder.clean():
            if not keep:
                row["observation"] = row.get("reason", "interrupted")
                _set(row, "INCONCLUSIVE", "workspace_retained")
            if show_retained:
                print(f"Local only: inspect retained workspace {folder.root}", file=sys.stderr)
            else:
                print("A test workspace was retained. Check the local temporary directory.", file=sys.stderr)


def _reconcile(rows: list[dict]) -> None:
    groups = defaultdict(list)
    by_case = defaultdict(list)
    for row in rows:
        groups[(row["filter"], row["changed"])].append(row)
        by_case[row["case_id"]].append(row)
    for attempts in by_case.values():
        signatures = {(r["status"], r["reason"], r["exit_code"], r["actual_file"], r["content_ok"])
                      for r in attempts}
        if len(signatures) > 1:
            for r in attempts:
                if r["status"] != "ERROR":
                    r["observation"] = r["reason"]
                    _set(r, "INCONCLUSIVE", "inconsistent_repeats")
    for group in groups.values():
        if any(r["value"] == "report" and r["status"] != "PASS" for r in group):
            for r in group:
                if r["status"] in ("PASS", "FAIL"):
                    r["observation"] = r["reason"]
                    _set(r, "INCONCLUSIVE", "control_failed")


def environment_info() -> dict:
    """Keep configured Windows ACP distinct from the ACP of this Python process."""
    configured = process = None
    if os.name == "nt":
        import winreg
        process = ctypes.windll.kernel32.GetACP()
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SYSTEM\CurrentControlSet\Control\Nls\CodePage") as key:
                configured = int(winreg.QueryValueEx(key, "ACP")[0])
        except (OSError, ValueError, TypeError):
            pass
    if os.name == "nt":
        # platform.version() can run a shell command even when the target is missing.
        system = "Windows"
        version = ".".join(map(str, sys.getwindowsversion()[:3]))
    else:
        system, version = platform.system(), platform.version()
    return {"system": system, "os_version": version,
            "system_ansi_code_page": configured, "process_ansi_code_page": process,
            "python": platform.python_version(), "python_bits": ctypes.sizeof(ctypes.c_void_p) * 8}


def run(cases: list[Case], repeat: int, *, show_retained=True) -> dict:
    environment = environment_info()
    acp = environment["process_ansi_code_page"]
    rows = []
    versions = {}
    ready = {}
    for case in cases:
        s = case.spec
        if s.name in ready:
            continue
        exe = resolve(s.program)
        version, filters = _probe(exe, s.check) if exe else (None, None)
        versions[s.name] = version
        issue = None if exe else "program_not_found"
        required = {"vmaf": "libvmaf", "psnr": "psnr"}.get(s.check)
        if required and filters is not None and required not in filters:
            issue = "filter_unavailable"
        ready[s.name] = exe, issue
    for iteration in range(1, repeat + 1):
        controls = {}
        for case in cases:
            key = (case.spec.name, case.changed)
            exe, issue = ready[case.spec.name]
            row = dict(run=iteration, case_id=case.case_id, filter=case.spec.name,
                       changed=case.changed, value=case.value, expected_file=case.filename,
                       actual_file=None, exact_name=False, exit_code=None, content_ok=None)
            start = time.monotonic()
            if issue:
                _set(row, "INCONCLUSIVE", issue)
            elif case.value != "report" and not controls.get(key):
                _set(row, "INCONCLUSIVE", "skipped_bad_control")
            else:
                try:
                    _execute(exe, case, row, acp, show_retained=show_retained)
                except (OSError, ValueError, subprocess.SubprocessError):
                    _set(row, "ERROR", "workspace_or_validation_error")
            row["duration_ms"] = round((time.monotonic() - start) * 1000)
            rows.append(row)
            if case.value == "report":
                controls[key] = row["status"] == "PASS"
    _reconcile(rows)
    counts = Counter(r["status"] for r in rows)
    status = next((s for s in ("ERROR", "INCONCLUSIVE", "FAIL") if counts[s]), "PASS")
    return dict(schema_version=1, pathmatrix_version=__version__, environment=environment,
                program_versions=versions, status=status, summary={s: counts[s] for s in
                ("PASS", "FAIL", "INCONCLUSIVE", "ERROR")}, results=rows)
