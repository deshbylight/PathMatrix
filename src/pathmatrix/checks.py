"""Content checks for the small, synthetic outputs in PathMatrix scenarios."""

import io
import json
import re
import tarfile
from pathlib import Path

SAMPLE = b"PathMatrix sample\n"
_LIMIT = 1024 * 1024
_JSON_MAX_DEPTH = 64
_PSNR_ROW = re.compile(rb"^\s*n:\s*([1-6])\s+\S+")


def _invalid_constant(_: str) -> None:
    # json.loads otherwise accepts NaN and Infinity outside the JSON grammar.
    raise ValueError


def _too_deep(value: object, depth: int = 0) -> bool:
    """Bound nesting independently of the Python JSON decoder's recursion limit."""
    if not isinstance(value, (dict, list)):
        return False
    if depth >= _JSON_MAX_DEPTH:
        return True
    children = value.values() if isinstance(value, dict) else value
    return any(_too_deep(item, depth + 1) for item in children)


def _vmaf(data: bytes) -> str | None:
    try:
        report = json.loads(data, parse_constant=_invalid_constant)
    except RecursionError:
        return "json_nesting_limit"
    except ValueError:
        return "invalid_json"
    if _too_deep(report):
        return "json_nesting_limit"
    frames = report.get("frames") if isinstance(report, dict) else None
    if not isinstance(frames, list) or len(frames) != 6:
        return "invalid_frame_count"
    for expected, frame in enumerate(frames):
        number = frame.get("frameNum") if isinstance(frame, dict) else None
        if type(number) is not int or number != expected:
            return "invalid_frame_sequence"
    return None


def _psnr(data: bytes) -> str | None:
    rows = data.splitlines()
    if len(rows) != 6:
        return "invalid_frame_count"
    for expected, row in enumerate(rows, start=1):
        match = _PSNR_ROW.match(row)
        if not match or int(match[1]) != expected:
            return "invalid_psnr_row"
    return None


def _tar(data: bytes) -> str | None:
    # Only the uncompressed fixture format. Never extract paths onto disk.
    if len(data) % tarfile.BLOCKSIZE:
        return "invalid_tar"
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
            item = archive.next()
            if (
                item is None
                or item.name != "sample.txt"
                or item.type not in (tarfile.REGTYPE, tarfile.AREGTYPE)
                or item.issparse()
            ):
                return "unexpected_tar_member"
            if item.size != len(SAMPLE):
                return "sample_mismatch"
            stream = archive.extractfile(item)
            if stream is None:
                return "invalid_tar"
            with stream:
                if stream.read(len(SAMPLE)) != SAMPLE:
                    return "sample_mismatch"
            # The sole member must be followed by two zero blocks and padding.
            # TarFile.next() alone can silently ignore a malformed next header.
            tail = data[archive.offset:]
            if len(tail) < 2 * tarfile.BLOCKSIZE or any(tail):
                return "invalid_tar_tail"
    except (tarfile.TarError, OSError, EOFError, ValueError, OverflowError, RecursionError):
        return "invalid_tar"
    return None


def validate(path: Path, check: str) -> str | None:
    """Return None on success or a public reason code with no file data."""
    if check not in ("nonempty", "sample", "vmaf", "psnr", "tar"):
        return "unknown_check"
    try:
        with path.open("rb") as stream:
            data = stream.read(1 if check == "nonempty" else _LIMIT + 1)
    except OSError:
        return "unreadable_output"
    if not data:
        return "empty_output"
    if len(data) > _LIMIT:
        return "output_too_large"
    if check == "nonempty":
        return None
    if check == "sample":
        return None if data == SAMPLE else "sample_mismatch"
    if check == "vmaf":
        return _vmaf(data)
    if check == "psnr":
        return _psnr(data)
    return _tar(data)
