# PM-01 · FFmpeg created the report under the wrong name

On one Windows host, all 48 FFmpeg processes exited with code 0. Eight
reports had the wrong filename. The JSON in those reports still contained
six frames. For example, a consumer looking for `отчёт.json` would have missed
the file saved as `РѕС‚С‡С‘С‚.json`.

The original [Netflix VMAF report #1568](https://github.com/Netflix/vmaf/issues/1568)
describes the problem on Windows with code page 936. The author of
[VMAF PR #1640](https://github.com/Netflix/vmaf/pull/1640) proposed changing
how the library opens an output file. Our experiment used a stock FFmpeg
build on a different code page. It did not test that patch.

## Reproduce the matrix

Use the project root and an installed PathMatrix CLI. Choose a trusted
FFmpeg executable with the `libvmaf` and `psnr` filters on PATH. The inputs
are synthetic. No external footage, network access or GPU is needed.
Choose an unused report filename.

```text
ffmpeg -version
pathmatrix plan examples/ffmpeg.toml
pathmatrix run examples/ffmpeg.toml --repeat 2 --report results.json
python tools/compare_baseline.py results.json
```

Run the comparison even if the matrix detects a failure. The matrix exit
code describes the test verdict. The comparison exit code describes whether
the two observations can be compared.

The [scenario](../../examples/ffmpeg.toml) generates a half-second, 320 × 240
test pattern at 12 fps and splits it into two identical video inputs. Each
run starts in a fresh directory. Only the filter log is written to disk.
The six values are `report`, `my report`, `café`, `отчёт`, `你好` and `test_🎬`.

1. Change the output stem in an ASCII working directory. Append `.json`
   for libvmaf or `.log` for the PSNR control.
2. Change the working directory name instead. Pass a fixed relative
   filename, `report.json` or `report.log`, to the filter.
3. Check the process exit code, the exact directory entry and the file
   contents independently. Repeat the entire matrix twice.

## Frozen observation

[Raw PM-01 data](ffmpeg-path-tests.json) · 2026-12-27 · Windows ·
ANSI code page 1251 · FFmpeg `9.0.2-full_build-www.gyan.dev`.

| Filter | Variable | Exact names | Reports with six records |
|---|---|---:|---:|
| libvmaf | Output filename | 4/12 | 12/12 |
| libvmaf | Working directory | 12/12 | 12/12 |
| psnr | Output filename | 12/12 | 12/12 |
| psnr | Working directory | 12/12 | 12/12 |

The 48 rows in `main_runs` cover six values, two filters, two roles and two
repeats. Four non-ASCII stems were each misnamed twice. The four initial
probes in `preliminary` are separate. The observed counts apply to this
particular machine and build. A corrected build may pass every case.

The fixture records six JSON frame records or six PSNR lines. PathMatrix
also checks that VMAF frame numbers run from 0 to 5 and PSNR row numbers
from 1 to 6. The summary fixture does not contain raw content for repeating
those stricter checks retroactively.

## Interpret differences

The [comparison tool](../../tools/compare_baseline.py) reads both files
without running any command from them. It pairs rows by `run`, `filter`,
`changed` and `value`, independently of ordering. It compares expected and
actual filenames, process exit code, exact-name match, content outcome
and status. Historical PASS and FAIL labels are derived from the recorded
exit code, exact name and six-record flag.

* **0** means the two complete observations were compared. Check the
  reported deltas for fixes or regressions.
* **1** is used only with `--strict` when a complete observation changed.
  An improvement also counts as a change.
* **2** indicates an unreadable or malformed report, incomplete or extra
  cases, or an ERROR or INCONCLUSIVE status. Check the control, executable
  version, filter availability and environment before attributing a cause.

Record the Windows build, system ANSI code page and FFmpeg version when
sharing results. Include only synthetic filenames. Review the report for
private data before sharing it with another project.
