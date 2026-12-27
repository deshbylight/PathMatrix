"""A new directory per run. Never descend into output directories during cleanup."""
import os
import stat
import tempfile
from pathlib import Path

from .checks import SAMPLE


def regular(file_stat: os.stat_result) -> bool:
    return stat.S_ISREG(file_stat.st_mode) and not reparse(file_stat) and file_stat.st_nlink == 1


def reparse(file_stat: os.stat_result) -> bool:
    return stat.S_ISLNK(file_stat.st_mode) or bool(
        getattr(file_stat, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


class Workspace:
    """Only remove ordinary files directly in the two folders we created."""

    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="pathmatrix-"))
        self.home = self.root.lstat()
        self.cwd: Path | None = None
        self.original: os.stat_result | None = None
        self.fixture = False

    def prepare(self, directory: str, fixture: bool) -> Path:
        self.cwd = self.root / directory
        self.cwd.mkdir()
        self.original = self.cwd.lstat()
        if fixture:
            with (self.cwd / "sample.txt").open("xb") as stream:
                stream.write(SAMPLE)
            self.fixture = True
        return self.cwd

    def _verify(self) -> None:
        if self.cwd is None or self.original is None:
            raise OSError("incomplete workspace")
        for path, before in [(self.root, self.home), (self.cwd, self.original)]:
            now = path.lstat()
            if reparse(now) or not stat.S_ISDIR(now.st_mode) or not os.path.samestat(before, now):
                raise OSError("workspace identity changed")

    def outputs(self) -> list[Path]:
        self._verify()
        assert self.cwd is not None
        items = list(self.cwd.iterdir())
        if self.fixture:
            source = self.cwd / "sample.txt"
            if not regular(source.lstat()) or source.stat().st_size != len(SAMPLE) or source.read_bytes() != SAMPLE:
                raise OSError("input changed")
            items = [item for item in items if item.name != "sample.txt"]
        return items

    def clean(self) -> bool:
        try:
            self._verify()
            assert self.cwd is not None
            files = list(self.cwd.iterdir())
            if any(not regular(f.lstat()) for f in files) or list(self.root.iterdir()) != [self.cwd]:
                return False
            for file in files:
                self._verify()
                if not regular(file.lstat()):
                    return False
                file.unlink()
            self.cwd.rmdir()
            self.root.rmdir()
            return True
        except OSError:
            return False
