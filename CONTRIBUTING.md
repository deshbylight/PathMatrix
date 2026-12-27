# Contributing to PathMatrix

Use synthetic files and trusted commands. A useful report names the tool, version, Windows build, system ANSI code page, expected outcome and a minimal scenario. Include a passing ASCII control. A fully passing run on a different configuration is also useful.

## Run the suite

Use a fresh Python 3.11+ environment. Inside the activated environment at the source root, run the following.

```powershell
python -m pip install .
python -m unittest discover -s tests -v
pathmatrix demo
pathmatrix plan ffmpeg --repeat 2
pathmatrix plan tar --repeat 2
```

The suite uses the standard library and runs local Python subprocesses. No FFmpeg installation or GPU is necessary. One test creates a hard link between its own temporary files. Use a filesystem and execution environment that allow this operation. The [Windows workflow](.github/workflows/test.yml) keeps external binary experiments separate from required tests.

## Add a case

1. Reproduce the behavior directly with a trusted binary and synthetic inputs. Include a positive control.
2. Start with a TOML file in `examples` and preview it locally. Keep a single changing path component per case.
3. Add a precise check and small positive and negative fixtures when the existing checks are insufficient. Preserve the independence of filename and content checks.
4. Exercise `demo`, a full run, and a replay. Record the version and locale. Include only reviewed, sanitized reports.
5. Keep the original FFmpeg baseline unchanged. Use `python tools/compare_baseline.py FILE --strict` when checking for exact historical parity. A corrected binary can legitimately produce different observations.

See the [report reference](docs/reference.md) for verdicts and redaction. Avoid private paths, raw CLI logs, proprietary files and user data.
