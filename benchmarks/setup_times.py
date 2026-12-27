"""Time local preparation only. Requires the reviewed downloads, x64 Windows, Python and Node."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PYTHON = [sys.executable, "-I", "-B"]
PACKAGES = {
    "memex": ("memex-repo.zip", "89af1149815bf89841592b03226890b69de9fc5c9beb881c3d3c0f9d5e80cea7"),
    "atago": ("atago.zip", "09ae718311f426b7d2ce757b6038170f7c16bf423822784c33d1f78a559c8d2c"),
    "scripttest": ("scripttest-3.0-py3-none-any.whl",
                   "d8140a72bd17dc7ecdbdd667c91e155f48e16ceba53bcfa7d470531a48800031"),
}


def prepare(name, folder, downloads):
    if name == "pathmatrix":
        return [*PYTHON, ROOT / "pm.py", "--help"]
    if name == "direct":
        return [*PYTHON, "-c", "import runpy,sys; runpy.run_path(sys.argv[1])",
                ROOT / "tools" / "direct_tar.py"]
    filename, digest = PACKAGES[name]
    path = downloads / filename
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected download for {name}")
    if name == "scripttest":
        return [*PYTHON, "-c",
                "import sys; sys.path.insert(0,sys.argv[1]); from scripttest import TestFileEnvironment",
                path]
    with zipfile.ZipFile(path) as archive:
        for f in archive.namelist():
            if name == "atago":
                if Path(f).name != "atago.exe":
                    continue
                target = folder / "atago.exe"
            else:
                if "/packages/memex/" not in f or f.endswith("/"):
                    continue
                relative = f.split("/packages/memex/")[1]
                if not relative.startswith(("lib/", "bin/", "corpus/")) and relative != "package.json":
                    continue
                target = folder / relative
            if not target.resolve().is_relative_to(folder):
                raise ValueError("Invalid archive entry")
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as stream:
                stream.write(archive.read(f))
    if name == "atago":
        return [folder / "atago.exe", "--version"]
    return ["node", folder / "bin/memex.js", "--help"]


if __name__ == "__main__":
    downloads = Path(sys.argv[1]).resolve()
    times = {key: [] for key in ("pathmatrix", "direct", *PACKAGES)}
    order = list(times)
    for i in range(3):
        for name in order[i:] + order[:i]:
            with tempfile.TemporaryDirectory() as work:
                start = time.perf_counter()
                cmd = prepare(name, Path(work).resolve(), downloads)
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, cwd=work, timeout=30)
                times[name].append(round(1000 * (time.perf_counter() - start), 2))
    print(json.dumps({"preparation_ms": times}, indent=2))
