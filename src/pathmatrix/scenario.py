"""Read trusted, local PathMatrix v1 scenarios without expanding commands."""

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
import re
import tomllib


@dataclass(frozen=True, slots=True)
class Scenario:
    name: str
    program: str
    args: tuple[str, ...]
    suffix: str
    check: str
    values: tuple[str, ...]
    timeout: int
    fixture: bool = False


_FIELDS = {"name", "program", "args", "suffix", "check", "fixture"}
_CHECKS = {"vmaf", "psnr", "tar", "sample", "nonempty"}
_DEVICE = re.compile(
    r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]", re.I
)
_PLACEHOLDER = "{output}"
_MAX_BYTES = 128 * 1024


def _values(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= 64 or raw[0] != "report":
        raise ValueError("values must contain 1 to 64 names starting with 'report'")
    for s in raw:
        # The same stem is used as a directory and inside quoted FFmpeg options.
        if (
            not isinstance(s, str)
            or not s
            or len(s) > 100
            or not s.isprintable()
            or s.startswith(("-", " "))
            or s.endswith((".", " "))
            or any(c in s for c in "<>:\"/\\|?*',;[]{}")
            or _DEVICE.fullmatch(s.partition(".")[0].rstrip())
        ):
            raise ValueError("unsafe Windows filename in values")
    if len(set(raw)) != len(raw):
        raise ValueError("duplicate filename in values")
    return tuple(raw)


def _arguments(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, list) or not all(
        isinstance(s, str) and "\0" not in s for s in raw
    ):
        raise ValueError("args must be an array of strings")
    templates = [s for s in raw if "{" in s or "}" in s]
    if len(templates) != 1 or templates[0].count(_PLACEHOLDER) != 1:
        raise ValueError("args must contain exactly one {output} placeholder")
    template = templates[0]
    if not (
        template == _PLACEHOLDER
        or re.fullmatch(r"--[\w-]+=\{output\}", template, re.ASCII)
        or re.fullmatch(
            r"[^{}]*[:=](?:log_path|stats_file)='\{output\}'", template
        )
    ):
        raise ValueError("invalid output template; use {output} without a path")
    return tuple(raw)


def _scenario(raw: object, values: tuple[str, ...], timeout: int) -> Scenario:
    if not isinstance(raw, dict) or raw.keys() - _FIELDS:
        raise ValueError("expected [[scenarios]] with supported fields")
    name = raw.get("name")
    if not isinstance(name, str) or not re.fullmatch(
        r"[a-zA-Z0-9][\w-]{0,47}", name, re.ASCII
    ):
        raise ValueError("scenario name must be an ASCII identifier")
    program = raw.get("program")
    if (
        not isinstance(program, str)
        or not program.strip()
        or not program.isprintable()
        or program != program.strip()
        or any(c in program for c in '{}"')
        or program.lower().endswith((".cmd", ".bat"))
    ):
        raise ValueError("program must name an executable")
    check = raw.get("check")
    if not isinstance(check, str) or check not in _CHECKS:
        raise ValueError("unknown output check")
    suffix = raw.get("suffix")
    if (
        not isinstance(suffix, str)
        or len(suffix) > 32
        or not re.fullmatch(r"(?:\.[A-Za-z0-9_-]+)+", suffix)
    ):
        raise ValueError("suffix must be a file extension starting with a dot")
    fixture = raw.get("fixture", False)
    if not isinstance(fixture, bool):
        raise ValueError("fixture must be a boolean")
    if fixture and any((s + suffix).casefold() == "sample.txt" for s in values):
        raise ValueError("output must not overwrite sample.txt")
    return Scenario(
        name, program, _arguments(raw.get("args")), suffix, check, values, timeout, fixture
    )


def config(name: str):
    """Resolve a local TOML file or a preset from a checkout, wheel or zipapp."""
    if name not in ("ffmpeg", "tar"):
        return Path(name)
    try:
        bundled = resources.files("pathmatrix.presets")
    except ModuleNotFoundError:
        bundled = Path(__file__).resolve().parents[2] / "examples"
    return bundled / f"{name}.toml"


def load(path) -> list[Scenario]:
    """Validate all scenarios before any run. Never echo paths or TOML in errors."""
    try:
        with path.open("rb") as stream:
            data = stream.read(_MAX_BYTES + 1)
    except (OSError, ValueError):
        raise ValueError("cannot read scenario file") from None
    if len(data) > _MAX_BYTES:
        raise ValueError("scenario file exceeds 128 KiB")
    try:
        config = tomllib.loads(data.decode("utf-8-sig"))
    except (ValueError, RecursionError):
        raise ValueError("invalid UTF-8 TOML scenario file") from None
    if config.keys() - {"version", "values", "timeout", "scenarios"}:
        raise ValueError("unknown top-level field")
    if type(config.get("version")) is not int or config["version"] != 1:
        raise ValueError("expected scenario version = 1")
    values = _values(config.get("values"))
    timeout = config.get("timeout", 15)
    if type(timeout) is not int or not 1 <= timeout <= 300:
        raise ValueError("timeout must be an integer from 1 to 300 seconds")
    entries = config.get("scenarios")
    if not isinstance(entries, list) or not entries:
        raise ValueError("expected one or more [[scenarios]]")
    result = [_scenario(item, values, timeout) for item in entries]
    if len({s.name.casefold() for s in result}) != len(result):
        raise ValueError("scenario names must be unique")
    return result
