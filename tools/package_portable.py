"""Assemble the offline PathMatrix Windows x64 reporter from two local inputs."""
from __future__ import annotations

import argparse
from email.parser import BytesParser
import hashlib
from io import BytesIO
from pathlib import Path
import tomllib
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
# Official python-3.14.11-embed-amd64.zip, including its original LICENSE.txt.
RUNTIME_SHA256 = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"


def runtime_files(path: Path) -> dict[str, bytes]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != RUNTIME_SHA256:
        raise ValueError("expected the original python-3.14.11-embed-amd64.zip")
    with ZipFile(BytesIO(raw)) as archive:
        if len(archive.infolist()) != 37:
            raise ValueError("incomplete embedded runtime")
        return {"runtime/" + name: archive.read(name) for name in archive.namelist()}


def package_files(path: Path) -> dict[str, bytes]:
    """Accept only the project's own modules and presets from a matching wheel."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project["version"]
    expected = {"pathmatrix/" + p.name: p for p in (ROOT / "src/pathmatrix").glob("*.py")}
    for name in ("__init__.py", "tar.toml", "ffmpeg.toml"):
        expected["pathmatrix/presets/" + name] = ROOT / "examples" / name
    if not {"pathmatrix/__init__.py", "pathmatrix/__main__.py", "pathmatrix/cli.py"} <= expected.keys():
        raise ValueError("missing PathMatrix sources")

    with ZipFile(path) as wheel:
        names = wheel.namelist()
        if path.suffix.lower() != ".whl" or len(set(names)) != len(names):
            raise ValueError("expected a wheel with unique entries")
        info = f"pathmatrix-{version}.dist-info/METADATA"
        if info not in names or wheel.getinfo(info).file_size > 1024 * 1024:
            raise ValueError(f"expected a PathMatrix {version} wheel")
        metadata = BytesParser().parsebytes(wheel.read(info), headersonly=True)
        if metadata["Name"] != "pathmatrix" or metadata["Version"] != version:
            raise ValueError("incorrect package name or version")
        modules = {n for n in names if n.startswith("pathmatrix/") and n.endswith((".py", ".toml"))}
        if modules != expected.keys():
            raise ValueError("wheel contents differ from the project modules and presets")
        files = {}
        for name, source in sorted(expected.items()):
            data = source.read_bytes()
            if wheel.getinfo(name).file_size != len(data) or wheel.read(name) != data:
                raise ValueError(f"wheel differs from checkout at {name}")
            files["runtime/" + name] = data
        return files


def launcher(scenario: str) -> bytes:
    script = rf"""@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
pushd "%~dp0" || (
    echo Cannot open the PathMatrix directory.
    pause
    exit /b 2
)
".\runtime\python.exe" -I -B -m pathmatrix diagnose {scenario}
set "pm_status=%ERRORLEVEL%"
popd
pause
exit /b %pm_status%
"""
    return script.replace("\n", "\r\n").encode("ascii")


def build(wheel: Path, python_zip: Path, destination: Path) -> None:
    if destination.suffix.lower() != ".zip":
        raise ValueError("destination must be a new .zip file")
    files = package_files(wheel)
    files.update(runtime_files(python_zip))
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    files["START.txt"] = (ROOT / "docs/PORTABLE.txt").read_bytes()
    if not files["LICENSE"].startswith(b"MIT License") or not files["START.txt"].strip():
        raise ValueError("missing project license or portable instructions")
    files["Diagnose-Tar.cmd"] = launcher("tar")
    files["Diagnose-FFmpeg.cmd"] = launcher("ffmpeg")

    # Prepare a deterministic archive before opening the destination for exclusive creation.
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo("PathMatrix/" + name)
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    with destination.open("xb") as stream:
        stream.write(buffer.getbuffer())
    print(f"{len(files)} files, SHA-256 {hashlib.sha256(buffer.getbuffer()).hexdigest()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path, metavar="WHEEL")
    parser.add_argument("python_zip", type=Path, metavar="PYTHON_ZIP")
    parser.add_argument("destination", type=Path, metavar="DESTINATION_ZIP")
    args = parser.parse_args()
    try:
        build(args.wheel, args.python_zip, args.destination)
    except FileExistsError:
        parser.error("destination already exists, choose a new ZIP filename")
    except (OSError, ValueError, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
