# PathMatrix

**Catch Windows command-line tools that write a file under the wrong name, even when they exit successfully.** PathMatrix checks the exit code, the actual directory entry and the file contents separately.

On a Windows machine with bsdtar 3.8.9, the requested archive was `Ā.tar`. Here is what [the test found](docs/cases/tar.md).

```text
PASS         #1 tar-output-ascii  ok
FAIL         #1 tar-output-macron  wrong_name
  expected 'Ā.tar'  found 'A.tar'  exit 0  valid content: True
```

## Compare two builds in CI

On a Windows runner with Python 3.11+ and two trusted executables, add the [PathMatrix Action](docs/action.md) to your job. Replace these paths with the builds you want to compare.

```yaml
- uses: deshbylight/PathMatrix@1a27147705b2db81d313a686a51c4cbdc795a6d2
  with:
    scenario: tar
    baseline: .\old\tar.exe
    candidate: .\new\tar.exe
    report: diff.json
```

The same check works locally in a 0.2.0 checkout with Python 3.11+.

```powershell
python pm.py check tar --baseline .\old\tar.exe --candidate .\new\tar.exe --report diff.json
```

Exit **1** means a passing case broke. Fixes cannot cancel regressions. Exit **2** means the result is unreliable. Both block CI. Exit **0** allows existing failures. Version 0.1.0rc1 only supports the earlier report comparison.

**Real example.** Two builds of curl 8.24.0 differed only in `ENABLE_UNICODE`. With Unicode disabled, four output names changed even though each transfer returned zero. [Read the investigation](docs/curl-windows.md) or inspect the [consumer workflow](https://github.com/deshbylight/PathMatrix/actions/runs/52078232572).

[Run the curl example and set up CI](docs/regressions.md) · [See the Windows jobs that caught a filename regression](https://github.com/deshbylight/PathMatrix/actions/runs/52075682896)

## Try it on Windows

In PowerShell with Python 3.11+ and a fresh virtual environment, run from this checkout to try the two tar cases. For the published package, see [PyPI](https://pypi.org/project/pathmatrix/).

```powershell
python -m pip install .
python -m pathmatrix replay tar --case tar-output-macron
```

The `exit 0` above belongs to tar. PathMatrix returns 1 for the detected mismatch. A passing result is useful too. Your build may preserve the name. The test generates a synthetic file, uses the Windows system archiver and uploads nothing.

<details>
<summary>Need a clean Python environment?</summary>

In the checkout, run `python -m venv .venv`. Use `.\.venv\Scripts\python.exe` in place of `python` in the commands here. You can also use a [portable kit](https://github.com/deshbylight/PathMatrix/releases) without setting up Python.

</details>

**No Python installed?** In [GitHub Releases](https://github.com/deshbylight/PathMatrix/releases), choose a Windows x64 ZIP, check its digest against `SHA256SUMS.txt` for that version, extract the whole archive and read `START.txt`. Run `Diagnose-Tar.cmd` to run the full diagnostic. The kit is unsigned.

[Downloads including pathmatrix.pyz](https://github.com/deshbylight/PathMatrix/releases) · [Quick start in Russian](START-RU.md)

## Compare two computers

Run these commands in a new writable directory. The tar diagnostic checks seven names as output filenames and working directories. It repeats each check twice.

```powershell
python -m pathmatrix diagnose tar --report local.json
python -m pathmatrix review local.json
```

An exit code of 1 from `diagnose` means a failure was observed. Continue with the review. The JSON file stays local and existing files are preserved. Review the fields before sharing anything.

Download the [four Windows runner reports](https://github.com/deshbylight/PathMatrix/releases/download/v0.1.0rc1/pathmatrix-0.1.0rc1-windows-reports.zip) and extract them beside `local.json`. Alternatively, ask a colleague to run the same diagnostic and use their reviewed report as the second file.

```powershell
python -m pathmatrix compare local.json tar-windows-2022-x64.json
```

**Eight failures on each system hid four changed results.** In [the recorded experiment](docs/windows-archives.md), `café.tar` lost its accent locally but passed on the servers. The Cyrillic filename did the reverse. Each case ran twice.

| Exit code | `diagnose` | `compare` |
|---|---|---|
| 0 | All checks passed | Same outcomes, possibly including failures |
| 1 | At least one failure | Outcomes changed in either direction |
| 2 | Inconclusive or error | Comparison unreliable |

## Test a tool you maintain

- **Plug in your own CLI.** The [minimal TOML scenario](docs/reference.md#toml-v1) declares a trusted program, its output argument and a content check. Preview it with `python -m pathmatrix plan writer.toml`, then run `python -m pathmatrix run writer.toml`.
- **Try it in CI.** The [example workflow](.github/workflows/archive-check.yml) tests Windows tar, Python’s tarfile and CMake with the same fixture. It records observed failures without blocking the build. [Read the experiment and adaptation notes](docs/windows-archives.md).
- **Check FFmpeg.** Run `python -m pathmatrix diagnose ffmpeg` with a trusted build on PATH that includes libvmaf and psnr. [One build](docs/cases/ffmpeg.md) returned zero in all 48 runs while writing eight reports under unexpected names.
- **Check the detector itself.** Run `python -m pathmatrix demo`. It deliberately simulates bad outputs and should print `Self-test PASS: 8/8 checks matched.`

## Evidence and feedback

[Windows tests on Python 3.11–3.14](https://github.com/deshbylight/PathMatrix/actions/workflows/test.yml) · [Four hosted diagnostics](https://github.com/deshbylight/PathMatrix/actions/runs/52069617528) · [Direct check without PathMatrix](docs/cases/tar.md#independent-check)

These results come from project-run tests. We have no confirmed external deployments yet. Does your Windows build preserve `Ā.tar`? A passing result, especially on a different system code page, is as useful as a failure.

[Share a short Windows result](https://github.com/deshbylight/PathMatrix/issues/new?template=windows-report.yml) · [What to include](docs/reporting.md) · [Contribute a test](CONTRIBUTING.md)

If this helped you reproduce a bug, a GitHub star helps other maintainers find the project.

## Scope and trust

- The current checks cover one small output file per run, up to 1 MiB for content checks. Input paths and long paths are outside this release.
- Only run trusted programs and configurations. They inherit your permissions. A fresh working directory prevents stale files from confusing the result. It provides no security sandbox.
- Reports omit raw command lines and directory paths. Local console output can include paths. Unknown names can be redacted, preventing exact comparison. A timeout or unexpected filesystem object can leave a test directory behind.

[CLI and report reference](docs/reference.md) · [Recorded demo](docs/diagnose.cast) · [From source](docs/source-examples.md) · [Build guide](docs/release.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md) · [MIT license](LICENSE)

The optional bundled Python runtime has its own license notices.
