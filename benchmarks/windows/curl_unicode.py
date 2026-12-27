"""Trace argument and output name changes in trusted Windows curl builds, offline."""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

NAMES = ("report", "my report", "café", "отчёт", "你好", "test_🎬", "Ā", "a?b")


def narrow(text: str, acp: int) -> bytes:
    # Model Windows' default best-fit mapping, including UTF-16 surrogate pairs.
    convert = ctypes.windll.kernel32.WideCharToMultiByte
    size = convert(acp, 0, text, -1, None, 0, None, None)
    if not size:
        raise ctypes.WinError()
    buf = ctypes.create_string_buffer(size)
    if not convert(acp, 0, text, -1, buf, size, None, None):
        raise ctypes.WinError()
    return buf.value


def trace(exe: Path, folder: Path, sample: Path, stem: str, acp: int, config: bool):
    filename = stem + ".txt"
    probe = stem + "|%{filename_effective}"
    argv = [exe, "-q", "--proto", "=file", "--silent", "--show-error"]
    stdin = b""
    if config:
        argv.extend(["--config", "-"])
        stdin = f'output = "{filename}"\nwrite-out = "{probe}"\n'.encode("utf-8")
    else:
        argv.extend(["--output", filename, "--write-out", probe])
    result = subprocess.run([*argv, sample.as_uri()], cwd=folder, input=stdin,
                            capture_output=True, timeout=15, check=True)
    entries = list(folder.iterdir())
    if len(entries) != 1 or entries[0].read_bytes() != sample.read_bytes():
        raise ValueError("Unexpected output or payload")
    marker, sep, effective = result.stdout.partition(b"|")
    if not sep:
        raise ValueError("Missing write-out marker")
    # Use a literal ? as a sanitization control. It is not a valid Windows filename.
    predicted = narrow(stem, acp)
    return dict(stem=stem, via="utf8-config" if config else "argv",
                marker_hex=marker.hex(), effective_hex=effective.hex(),
                expected_ansi_hex=predicted.hex(), expected_utf8_hex=stem.encode().hex(),
                predicted_ansi_file=predicted.decode(f"cp{acp}", "replace").replace("?", "_") + ".txt",
                observed=entries[0].name, exit_code=result.returncode, content_ok=True)


def inspect(exe: Path, acp: int):
    exe = exe.resolve(strict=True)
    version = subprocess.check_output([exe, "-q", "--version"], timeout=15)
    features = next(line for line in version.splitlines() if line.startswith(b"Features:"))
    rows = []
    with TemporaryDirectory() as work:
        sample = Path(work) / "sample.txt"
        sample.write_bytes(b"PathMatrix sample\n")
        for config in (False, True):
            for stem in NAMES:
                with TemporaryDirectory(dir=work) as folder:
                    rows.append(trace(exe, Path(folder), sample, stem, acp, config))
    return dict(version=version.split()[1].decode("ascii"),
                unicode_feature=b"Unicode" in features.split(),
                sha256=hashlib.sha256(exe.read_bytes()).hexdigest(), results=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", nargs="+", type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("this experiment requires Windows")
    page = ctypes.windll.kernel32.GetACP()
    print(json.dumps({"probe_acp": page, "builds": [inspect(exe, page) for exe in args.builds]},
                     ensure_ascii=True, indent=2))
