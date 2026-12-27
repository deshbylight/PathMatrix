"""Independent Windows tar trial using the unmodified ScriptTest 3.0 wheel."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import tempfile
from time import perf_counter

WHEEL_SHA256 = "d8140a72bd17dc7ecdbdd667c91e155f48e16ceba53bcfa7d470531a48800031"
STEMS = ("report", "my report", "café", "отчёт", "你好", "test_🎬", "Ā")
PAYLOAD = b"PathMatrix sample\n"
BASELINE = Path(__file__).resolve().parents[2] / "docs/cases/windows-tar-0.1.0a1.json"


def valid_archive(path):
    try:
        with tarfile.open(path, "r:") as archive:
            members = archive.getmembers()
            if len(members) != 1:
                return False
            item = members[0]
            if item.name != "sample.txt" or not item.isfile() or item.size != len(PAYLOAD):
                return False
            with archive.extractfile(item) as data:
                return data.read() == PAYLOAD
    except (OSError, EOFError, tarfile.TarError):
        return False


def observe(environment, exe, changed, value):
    name = (value if changed == "output_filename" else "report") + ".tar"
    folder = value if changed == "working_directory" else "wd"
    with tempfile.TemporaryDirectory() as tmp:
        env = environment(str(Path(tmp) / folder), start_clear=False,
                          ignore_hidden=False, split_cmd=False)
        env.writefile("sample.txt", PAYLOAD)
        result = env.run(str(exe), "-c", "-f", name, "sample.txt",
                         expect_error=True, quiet=True)
        actual = valid = None
        if result.returncode == 0:
            [entry] = result.files_created.values()
            actual = entry.path
            valid = entry.file and valid_archive(entry.full)
        return dict(expected_file=name, actual_file=actual, exact_name=actual == name,
                    exit_code=result.returncode, content_ok=valid,
                    stderr_present=bool(result.stderr))


def key(row):
    return row["run"], row["changed"], row["value"]


def main():
    if len(sys.argv) != 2 or os.name != "nt" or sys.maxsize < 2**32:
        raise SystemExit("Use 64-bit Windows Python and pass the ScriptTest 3.0 wheel path.")
    start = perf_counter()
    wheel = Path(sys.argv[1]).resolve(strict=True)
    if not wheel.is_file() or hashlib.sha256(wheel.read_bytes()).hexdigest() != WHEEL_SHA256:
        raise SystemExit("Unexpected wheel digest")
    sys.path.insert(0, str(wheel))
    from scripttest import TestFileEnvironment
    imported = perf_counter()
    exe = Path(os.environ["SystemRoot"]) / "System32" / "tar.exe"
    version = subprocess.check_output([exe, "--version"], text=True).split()[:2]
    machine = dict(system=platform.system(), os_version=platform.version(),
                   python=platform.python_version(), architecture=platform.machine(),
                   runner_acp=ctypes.windll.kernel32.GetACP(), tar=" ".join(version))
    started = perf_counter()
    rows = [dict(run=n, changed=role, value=s, **observe(TestFileEnvironment, exe, role, s))
            for n in (1, 2) for role in ("output_filename", "working_directory") for s in STEMS]
    ended = perf_counter()
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))["results"]
    reference = {key(r): r for r in baseline}
    if len(rows) != len(baseline) or len(reference) != len(rows) or set(map(key, rows)) != reference.keys():
        raise SystemExit("Incompatible baseline matrix")
    checks = ("expected_file", "actual_file", "exact_name", "exit_code", "content_ok")
    differences = [key(r) for r in rows if any(r[k] != reference[key(r)][k] for k in checks)]
    report = dict(scripttest="3.0", environment=machine,
                  wheel_check_and_import_ms=round((imported-start)*1000, 2),
                  matrix_ms=round((ended-started)*1000, 2),
                  differences=differences, rows=rows)
    print(json.dumps(report, ensure_ascii=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
