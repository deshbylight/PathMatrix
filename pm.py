"""Run a local checkout without installing PathMatrix."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from pathmatrix.cli import main
    raise SystemExit(main())
