# PathMatrix

**Catch Windows CLI tools that write the wrong filename and still exit 0.** PathMatrix checks the exit code, the name on disk and the file contents separately. Use it to compare two builds in CI or reproduce a bug on another PC.

[Install from PyPI](https://pypi.org/project/pathmatrix/0.2.0/) · [Portable Windows kit](https://github.com/deshbylight/PathMatrix/releases/tag/v0.2.0) · [Try the GitHub Action](docs/action.md#try-it-in-an-empty-repository) · [Why curl wrote A.txt](docs/curl-windows.md)

## Try it on Windows

Run these two commands in PowerShell with Python 3.11+ and Windows tar. A fresh virtual environment is recommended.

```powershell
python -m pip install "pathmatrix==0.2.0"
python -m pathmatrix replay tar --case tar-output-macron
```

On [Windows with bsdtar 3.8.9](docs/cases/tar.md) and system code page 1251, we asked for `Ā.tar` and got `A.tar`. The archive contained the right bytes.

```text
PASS         #1 tar-output-ascii  ok
FAIL         #1 tar-output-macron  wrong_name
  expected 'Ā.tar'  found 'A.tar'  exit 0  valid content: True
```

Here `exit 0` belongs to tar. PathMatrix exits **1** for the mismatch. Two passes mean your build preserved both names. Exit **2** means the test could not give a reliable answer. The check uses synthetic files and uploads nothing.

**Can a build change fix it?** On the same Windows host, [relinking bsdtar 3.8.12 with a UTF-8 manifest](docs/bsdtar-windows.md) raised the pass count from 20/28 to 28/28. Reversing the comparison caught eight regressions.

**What did your machine write?** [Share the two case results](https://github.com/deshbylight/PathMatrix/issues/new?template=windows-report.yml) if you like. A pass on a UTF-8 system is especially useful. Leave out paths and raw logs.

<details>
<summary>Need a clean Python environment?</summary>

Run `python -m venv .venv` in an empty directory. Use `.\.venv\Scripts\python.exe` in place of `python` in the commands here.

</details>

**No Python installed?** In [GitHub Releases](https://github.com/deshbylight/PathMatrix/releases), choose a Windows x64 ZIP, check its digest against `SHA256SUMS.txt` for that version, extract the whole archive and read `START.txt`. Run `Diagnose-Tar.cmd` to run the full diagnostic. The kit is unsigned.

[Downloads including pathmatrix.pyz](https://github.com/deshbylight/PathMatrix/releases) · [Quick start in Russian](START-RU.md)

## Compare two builds in CI

**Start with a working example.** [Copy one workflow](docs/action.md#try-it-in-an-empty-repository) to compare Python 3.11 and 3.14 on a Windows runner. It needs no project checkout or test binaries of your own.

If your job already has Python 3.11+ and two trusted executables, replace these paths with the builds you want to compare.

```yaml
- uses: deshbylight/PathMatrix@v0.2.0
  with:
    scenario: tar
    baseline: .\old\tar.exe
    candidate: .\new\tar.exe
    report: diff.json
```

The same check works locally after the PyPI install above.

```powershell
python -m pathmatrix check tar --baseline .\old\tar.exe --candidate .\new\tar.exe --report diff.json
```

Exit **1** means a passing case broke. Fixes cannot cancel regressions. Exit **2** means the result is unreliable. Both block CI. Exit **0** allows existing failures. [Pin the Action to a commit and save the diff](docs/action.md#compare-two-executables).

**What can a regression look like?** We built curl 8.24.0 twice, changing only `ENABLE_UNICODE`. With Unicode disabled, four output names changed even though each transfer returned zero. [Read the controlled experiment](docs/curl-windows.md). A [separate Windows test of the released Action](https://github.com/deshbylight/PathMatrix/actions/runs/52079803128) compared two curl distributions.

[Run the curl comparison](docs/regressions.md) · [Tell us how a build comparison went](https://github.com/deshbylight/PathMatrix/issues/new?template=ci-feedback.yml)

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

These results come from project-run tests. We have no confirmed external deployments yet. If you have tried the check in your project, [share a result or a public CI link](https://github.com/deshbylight/PathMatrix/issues/new?template=ci-feedback.yml). Setup problems are useful feedback too.

[Share a short Windows result](https://github.com/deshbylight/PathMatrix/issues/new?template=windows-report.yml) · [What to include](docs/reporting.md) · [Contribute a test](CONTRIBUTING.md)

If this helped you reproduce a bug, a GitHub star helps other maintainers find the project.

## Scope and trust

- The current checks cover one small output file per run, up to 1 MiB for content checks. Input paths and long paths are outside this release.
- Only run trusted programs and configurations. They inherit your permissions. A fresh working directory prevents stale files from confusing the result. It provides no security sandbox.
- Reports omit raw command lines and directory paths. Local console output can include paths. Unknown names can be redacted, preventing exact comparison. A timeout or unexpected filesystem object can leave a test directory behind.

[CLI and report reference](docs/reference.md) · [Recorded demo](docs/diagnose.cast) · [From source](docs/source-examples.md) · [Build guide](docs/release.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md) · [MIT license](LICENSE)

The optional bundled Python runtime has its own license notices.
