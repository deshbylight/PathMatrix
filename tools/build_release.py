"""Build local distributions in a fresh directory. No package uploads or network calls."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import package_portable
import package_pyz

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
PREFIX = f"pathmatrix-{VERSION}"
FILES = (
    "README.md", "PYPI.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md", "START-RU.md",
    ".gitignore", ".gitattributes", "LICENSE", "MANIFEST.in", "pm.py", "pyproject.toml", "action.yml",
)
# These folders are part of the public tree. Never package a workspace by globbing its root.
GLOBS = (
    "src/pathmatrix/*.py", "tests/test_*.py", "tools/*.py", ".github/*/*.yml",
    "examples/__init__.py", "examples/ffmpeg.toml", "examples/tar.toml",
    "docs/*.md", "docs/PORTABLE.txt", "docs/*.cast", "docs/cases/*.md", "docs/cases/*.json",
    "docs/cases/*.jsonl",
    "benchmarks/*.md", "benchmarks/*.py", "benchmarks/setup-times.json",
    "benchmarks/*/*.md", "benchmarks/*/*.py", "benchmarks/*/*.json", "benchmarks/*/*.jsonl",
    "benchmarks/atago/*.yaml", "benchmarks/memex/*.mjs", "benchmarks/windows/*.cs",
    "benchmarks/windows/acp/*.json", "benchmarks/windows/tarfile.toml",
)


def inputs():
    files = {ROOT / name for name in FILES}
    for pattern in GLOBS:
        files.update(ROOT.glob(pattern))
    for file in sorted(files):
        if not file.is_file() or file.is_symlink() or file.resolve() != file.absolute():
            raise ValueError(f"Unexpected source entry {file.name}")
        yield file.relative_to(ROOT).as_posix(), file.read_bytes()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_sdist(archive, files):
    with tarfile.open(archive, "r:gz") as source:
        contents = {}
        for member in source:
            if member.isdir():
                continue
            require(member.isfile() and member.name.startswith(PREFIX + "/"), "unexpected sdist entry")
            name = member.name[len(PREFIX) + 1:]
            require(name not in contents and ".." not in name.split("/"), "duplicate or invalid entry")
            contents[name] = source.extractfile(member).read()
    for name, data in files.items():
        if name in (".gitignore", ".gitattributes"):
            continue
        require(contents.get(name) == data, f"sdist missing or changed {name}")
    extras = set(contents) - files.keys()
    require(all(n in ("PKG-INFO", "setup.cfg") or n.startswith("pathmatrix.egg-info/")
                for n in extras), "unexpected extra sdist files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="a NEW directory")
    parser.add_argument("--runtime", type=Path, help="optional original CPython 3.14.11 embeddable x64 ZIP")
    args = parser.parse_args()
    dest = args.destination.resolve()
    files = dict(inputs())
    dest.mkdir()
    with tempfile.TemporaryDirectory(prefix="pm-build-") as directory:
        stage = Path(directory)
        for name, data in files.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        # Default build sequence constructs the wheel from the source distribution.
        subprocess.run([sys.executable, "-I", "-B", "-m", "build", "--no-isolation",
                        "--outdir", dest, stage], check=True)

    sdist = dest / (PREFIX + ".tar.gz")
    wheel = dest / (PREFIX + "-py3-none-any.whl")
    verify_sdist(sdist, files)
    subprocess.run([sys.executable, "-I", "-B", "-m", "twine", "check", "--strict",
                    sdist, wheel], check=True)
    package_pyz.build(wheel, dest / "pathmatrix.pyz")
    if args.runtime is not None:
        package_portable.build(wheel, args.runtime, dest / (PREFIX + "-windows-x64.zip"))
    with ZipFile(dest / (PREFIX + "-source.zip"), "x") as archive:
        for name, data in files.items():
            archive.writestr(ZipInfo("PathMatrix/" + name), data, compress_type=ZIP_DEFLATED)
    artifacts = sorted(dest.iterdir())
    with (dest / "SHA256SUMS.txt").open("x", encoding="ascii", newline="\n") as out:
        for path in artifacts:
            if path.suffix in (".zip", ".whl", ".pyz"):
                with ZipFile(path) as archive:
                    require(archive.testzip() is None, "corrupt ZIP entry")
            print(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name, file=out)
    print(f"Verified {len(artifacts)} local artifacts for {VERSION}. No upload.")


if __name__ == "__main__":
    main()
