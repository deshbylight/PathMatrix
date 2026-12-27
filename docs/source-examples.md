# Running PathMatrix from source

Run the following examples from the root of a source checkout. For installation from PyPI, start with the [main guide](../README.md).

## Try it in a minute

Use Python 3.11+ in PowerShell to run the offline self-test.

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

See the [comparison with other tools](../benchmarks/COMPARISON-RU.md) and [changelog](../CHANGELOG.md).
