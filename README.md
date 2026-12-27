# PathMatrix · Windows CLI output path testing

[Download 0.1.0rc1 for Windows](https://github.com/deshbylight/PathMatrix/releases/tag/v0.1.0rc1) · [Windows checks](https://github.com/deshbylight/PathMatrix/actions/workflows/test.yml) · [Report a finding](https://github.com/deshbylight/PathMatrix/issues/new/choose)

Reproduce a Windows filename bug on another computer. Check the exit code, **actual directory entry** and file contents, then compare two reviewed JSON reports offline.

```text
FAIL         #1 libvmaf-output-cyrillic  wrong_name
  expected 'отчёт.json'  found 'РѕС‚С‡С‘С‚.json'  exit 0  valid content: True
```

This happened with [one FFmpeg build](docs/cases/ffmpeg.md). The same binary can behave differently on another machine.

[Быстрый старт на русском](START-RU.md) · [Scenarios and JSON](docs/reference.md) · [Tar case study](docs/cases/tar.md) · [Windows observations](benchmarks/windows/README.md)

## Send one command to the person seeing the issue

Give them the verified `pathmatrix.pyz` file and the exact command below. It runs the Windows system archiver with generated inputs. It needs Python 3.11+ and no installation of PathMatrix.

```powershell
python .\pathmatrix.pyz diagnose tar
```

**Without Python** on Windows x64, extract the complete portable ZIP in a writable folder and double-click `Diagnose-Tar.cmd`. For FFmpeg use `Diagnose-FFmpeg.cmd` or substitute `ffmpeg` for `tar`. A trusted FFmpeg build with the libvmaf and psnr filters must already be on PATH.

The report stays local. Review it with `python .\pathmatrix.pyz review pathmatrix-tar.json` and open the JSON before sharing. Only send the reviewed file or a short summary if you choose. Never send private inputs or raw logs. See the [field guide](docs/reporting.md) and [recorded terminal demo](docs/diagnose.cast).

## Compare the returned report

Save their reviewed copy as `other.json`. Run the same preset locally. From the source directory, run the following in PowerShell.

```powershell
python .\pm.py diagnose tar --report local.json
python .\pm.py review other.json
python .\pm.py compare local.json other.json
```

Each diagnostic uses the fixed built-in cases twice, including ASCII controls. It writes a new report even for a missing program. An observed failure gives `diagnose` exit 1. Continue with the comparison. A comparison returning 0 can mean **both computers reproduce the same failure**. Check the failure counts. Exit 2 indicates an unreliable comparison. Existing report files are never overwritten.

## Try it in a minute

Use Python 3.11+ in PowerShell. From the extracted source directory containing `pm.py`, run the offline self-test.

```powershell
python .\pm.py demo
```

The demo creates eight temporary runs using Python alone. It includes a renamed file, a missing file and a corrupt file. All child processes exit with code 0. Look for `Self-test PASS: 8/8 checks matched.`

If you have the local wheel, you can install the CLI in a dedicated environment. Run these commands in the directory containing the wheel. No package index or runtime dependencies are required.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index .\pathmatrix-0.1.0rc1-py3-none-any.whl
.\.venv\Scripts\pathmatrix.exe demo
```

## Reproduce a finding

From the source directory, preview the exact cases, run the built-in Windows archiver, and repeat one case with its ASCII control. Pick fresh report names for each run.

```powershell
python .\pm.py plan tar --repeat 2
python .\pm.py run tar --repeat 2 --report tar-run.json
python .\pm.py replay tar --case tar-output-accent
```

The optional FFmpeg checks need a trusted `ffmpeg.exe` on PATH, with `libvmaf` and `psnr`. Six frames are generated in memory. No media download is needed.

```powershell
python .\pm.py plan ffmpeg --repeat 2
python .\pm.py run ffmpeg --repeat 2 --report ffmpeg-run.json
python .\pm.py replay ffmpeg --case libvmaf-output-cyrillic
python .\tools\compare_baseline.py ffmpeg-run.json
```

For the installed CLI, replace `python .\pm.py` with `pathmatrix` inside the activated environment. Both scenarios ship with the wheel. The historical comparison tool and its reference data are in the source distribution.

| Exit | Meaning for run and replay |
|---:|---|
| 0 | All selected checks passed. |
| 1 | At least one failure was observed with a working control. |
| 2 | Some checks were inconclusive, an error occurred or the input was invalid. Inspect each row. |
| 130 | The user interrupted the command. |

## Compare saved results offline

```powershell
python .\pm.py compare benchmarks/windows/py64-tar.json benchmarks/windows/wow64-tar.json
python .\pm.py compare benchmarks/windows/acp/default.json benchmarks/windows/acp/UTF-8.json
```

The first pair has 28 matching observations including eight failures. The second pair comes from a controlled test writer and has four changed outcomes. `compare` returns 0 for equal observations, 1 for a difference and 2 for an unreliable comparison. It never launches a program from a report.

See the [comparison with other tools](benchmarks/COMPARISON-RU.md) and [changelog](CHANGELOG.md).

## Results from one Windows machine

Windows 10.0.26300, system ANSI code page 1251, Python 3.12.2. Each case was run twice.

| Program | Runs | Passed | Wrong name with exit 0 | Nonzero exit |
|---|---:|---:|---:|---:|
| [FFmpeg 9.0.2, libvmaf and PSNR](docs/cases/windows-ffmpeg-0.1.0a1.json) | 48 | 40 | 8 | 0 |
| [Windows bsdtar 3.8.9](docs/cases/windows-tar-0.1.0a1.json) | 28 | 20 | 4 | 4 |

The numbers count executions, including repeats. They do not measure prevalence. All wrong-name cases passed the content checks. Both working-directory groups passed. A change in the Windows build, locale, system ANSI code page or binary can change the outcome.

## Scope and trust

- Read the [scenario](examples/tar.toml) and check `plan` locally. Run only trusted TOML and programs. Each program inherits your permissions and environment. A fresh directory provides isolation from stale test outputs, with no security sandbox.
- The CLI supports one small output file per run, up to 1 MiB for content checks. The current matrix covers the output filename and working directory. Input path handling and long paths remain outside this release candidate.
- Reports omit raw command lines and directory paths. Review JSON before sharing. Local console output can show your executable path, custom names and any retained temporary directories.
- Existing report files are preserved. A timeout, interruption or unexpected filesystem object can leave a test directory for manual inspection.

See [CONTRIBUTING.md](CONTRIBUTING.md) to run tests or add a reproducer. [Build and release instructions](docs/release.md) · [Security](SECURITY.md). PathMatrix is licensed under [MIT](LICENSE). The optional bundled Python runtime has its own license notices.
