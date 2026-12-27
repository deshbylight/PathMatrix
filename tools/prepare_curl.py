"""Create a trusted local-only curl scenario inside a NEW directory."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    folder = parser.parse_args().directory.resolve()
    folder.mkdir()
    sample = folder / "sample.txt"
    sample.write_bytes(b"PathMatrix sample\n")
    # Disable curlrc before all other flags. Allow only local file transfers.
    args = ["-q", "--proto", "=file", "--silent", "--output", "{output}", sample.as_uri()]
    scenario = """version = 1
values = ["report", "my report", "café", "отчёт", "你好", "test_🎬", "Ā"]

[[scenarios]]
name = "curl"
program = "curl"
suffix = ".txt"
check = "sample"
"""
    (folder / "curl.toml").write_text(scenario + "args = " + json.dumps(args) + "\n", encoding="utf-8")
    print("Created sample.txt and curl.toml. The TOML contains a local path. Keep it private.")


if __name__ == "__main__":
    main()
