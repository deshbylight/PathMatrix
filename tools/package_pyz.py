"""Produce a no-install, standard-library zipapp from the checked local wheel."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from package_portable import ROOT, package_files


def build(wheel: Path, destination: Path):
    if destination.suffix.lower() != ".pyz":
        raise ValueError("choose a new .pyz filename")
    files = {path.removeprefix("runtime/"): data for path, data in package_files(wheel).items()}
    files["__main__.py"] = b"from pathmatrix.cli import main\nraise SystemExit(main())\n"
    files["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    with ZipFile(destination, "x") as archive:
        for name, data in sorted(files.items()):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.wheel, args.destination)
