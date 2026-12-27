"""Small independent Windows tar control for the case study. No PathMatrix imports."""
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

STEMS = ("report", "my report", "café", "отчёт", "你好", "test_🎬", "Ā")
PAYLOAD = b"PathMatrix sample\n"


def observe(exe, role, stem):
    filename = (stem if role == "output_filename" else "report") + ".tar"
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp) / (stem if role == "working_directory" else "wd")
        cwd.mkdir()
        (cwd / "sample.txt").write_bytes(PAYLOAD)
        child = subprocess.run(
            [exe, "-c", "-f", filename, "sample.txt"], cwd=cwd,
            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=15,
        )
        observed = valid = None
        if child.returncode == 0:
            [archive] = [p for p in cwd.iterdir() if p.name != "sample.txt"]
            observed = archive.name
            with tarfile.open(archive, "r:") as contents:
                [member] = contents.getmembers()
                valid = (member.name == "sample.txt" and member.isfile()
                         and contents.extractfile(member).read() == PAYLOAD)
        return dict(expected_file=filename, actual_file=observed, exit_code=child.returncode,
                    exact_name=observed == filename, content_ok=valid)


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("This control uses the Windows system tar.exe.")
    program = Path(os.environ["SystemRoot"]) / "System32" / "tar.exe"
    for run in (1, 2):
        for changed in ("output_filename", "working_directory"):
            for value in STEMS:
                row = observe(program, changed, value)
                print(json.dumps(dict(run=run, changed=changed, value=value, **row)))
