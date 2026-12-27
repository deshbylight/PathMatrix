# Windows tar with ScriptTest 3.0

ScriptTest exposes the observed filename through `files_created`. Adding an exact-name assertion and a tar reader detected the same four silent name changes and four nonzero exits as PathMatrix. The [28 observations](windows-x64.json) match the [reference](../../docs/cases/windows-tar-0.1.0a1.json) by repetition, role, stem, requested name, observed name, exact match, exit code and content check.

## Reproduce

From the repository root with 64-bit Windows Python, use a fresh directory for the wheel.

1. Obtain the [ScriptTest 3.0 wheel from PyPI](https://pypi.org/project/scripttest/3.0/#files).
2. Run the [trial](trial.py) with the wheel path. The script verifies its SHA-256 digest and imports it directly without installation.

```powershell
python -I -B .\benchmarks\scripttest\trial.py .\scripttest-3.0-py3-none-any.whl
```

Read `differences` for changed rows. A successful script exit means the comparison ran. The results count two repeats of seven stems in two path roles. On Windows 10.0.26300, Python 3.12.2, runner ACP 1251 and bsdtar 3.8.9, one command took 1.279 s, including 11 ms to check and import the wheel and 1.101 s for the 28 trials. This excludes acquisition and authoring. One timing cannot establish a speed advantage.

## What required extra code

[ScriptTest](https://scripttest.readthedocs.io/en/stable/) ran the command, wrote the fixture and tracked filesystem changes. The recipe supplied the matrix, exact-name comparison, independent tar member and byte checks, and baseline comparison. It uses `expect_error=True` to retain nonzero results. This wheel uses the Windows shell internally, so this trial passes only fixed synthetic arguments.

A separate probe kept the default error assertions for four output stems. The ASCII control passed and `你好.tar` raised an assertion on exit 1. Requests for `café.tar` and `Ā.tar` returned successfully with empty stderr. Their actual names, `cafe.tar` and `A.tar`, were visible in `files_created`. To repeat that probe, omit `expect_error=True` in a local copy and select each of those stems individually. The 28-row measurement excludes these probes.
