# Catch filename regressions before an upgrade

Use `check` when you have both executables on a Windows machine. Use `compare --fail-on regression` when you already have two compatible v1 observations. Both commands are local. Only use trusted binaries and scenarios. Each tested program runs with your permissions.

These examples use Python 3.11+ in a checkout of PathMatrix 0.2.0. With the 0.2.0 wheel installed, replace `python pm.py` with `python -m pathmatrix`. The settings and helper under `benchmarks` and `tools` ship in the source archive.

## Try it without downloading a test program

Run this from the checkout in PowerShell. The first command compares two saved observations from [a Windows code page experiment](../benchmarks/windows/README.md). It should exit 1. Reverse the order to see four fixes and exit 0. These files demonstrate a change of environment, not a software update.

```powershell
$good = 'benchmarks/windows/acp/UTF-8.json'
$bad = 'benchmarks/windows/acp/default.json'
python pm.py compare $good $bad --fail-on regression
$LASTEXITCODE
python pm.py compare $bad $good --fail-on regression --json
$LASTEXITCODE
```

Without `--fail-on regression`, `compare` exits 1 for changes in either direction. Use the same matrix and repeat count on both sides. Redacted filenames and custom aliases prevent exact offline comparisons. For a trusted custom TOML use `check`, which compares the observations before removing private details.

## Test two executables

Set `$before` and `$after` to the executable files from two installations. The following example compares the system curl with a local copy of another build. `prepare_curl.py` creates a **new** directory with a tiny file and a TOML scenario. It disables curl's default configuration and permits only `file://` transfers. Keep the generated TOML private because it references a local path.

```powershell
$before = Join-Path $env:SystemRoot 'System32\curl.exe'
$after = 'C:\tools\candidate\curl.exe'
python tools/prepare_curl.py local-curl
python pm.py check local-curl/curl.toml --baseline $before --candidate $after --report diff.json
$LASTEXITCODE
```

To reproduce just one failure and its ASCII control, use the case ID in the report. To see the controls and arguments in advance, run `plan` locally. It shows the program configured in the TOML. `check` always uses the supplied executables.

```powershell
python pm.py check local-curl/curl.toml --baseline $before --candidate $after --case scenario-1-output-macron --repeat 2 --json
```

The same interface works with `tar`, `ffmpeg` and a [custom TOML scenario](reference.md#toml-v1). Each invocation can target one program. Use `--case` or split a file if it contains multiple programs. To compare Python installations use [tarfile.toml](../benchmarks/windows/tarfile.toml), which runs `python -I -B -m tarfile` and verifies the archive payload.

## Interpret the result

PathMatrix runs the reference first and then the candidate, in fresh test directories on the same host. A matrix with seven names, two roles and two repeats produces 28 paired observations from 56 invocations. Each repeated failure counts separately. `--repeat` accepts 1 through 20 and defaults to 2 for `check`.

| Before | After | Classification | Blocks CI |
| --- | --- | --- | --- |
| PASS | FAIL | `regression` | Yes, even if a different case was fixed |
| FAIL | PASS | `fix` | No |
| FAIL | FAIL | `existing_failure` or `changed_failure` when details differ | No |
| PASS | PASS | `pass` | No |
| Unreliable on either side | | `INCONCLUSIVE` | Yes |

Exit **0** means there are no new failures. Exit **1** means at least one regression. Exit **2** means the comparison could not be established. Check the ASCII control, missing executable or filter, unstable repeats, timeouts and report destination before retrying. An unreliable observation invalidates the whole comparison. Use `compare` with the default policy when a change to an already failing case must also block CI.

`--json` writes a machine-readable diff to stdout. `check --report diff.json` saves the same object to a new file in an existing directory. Existing files are never replaced. Look at `status`, `summary.regressions`, `summary.fixes` and `results[].outcome`. Each row has a case ID, repeat number, before and after status, reason and exit code, plus the names of changed fields. When inconclusive, `summary` is null and `results` is empty. Inspect `error` and any `problems`. Diffs are final outputs. Use the original v1 observations for `review` or `compare`.

The live report includes OS and Python details, code pages, executable SHA-256 digests and available numeric versions. `same_binary` flags identical bytes. A file version can differ from a product version. Hashes cover the executables only. DLLs, filters, manifests, build flags and local settings may affect the outcome. The diff omits executable paths, filenames, custom scenario names and arguments. Review it before sharing.

## Use it in GitHub Actions

The [PathMatrix Action](action.md) runs directly from its pinned source. It supports both live and offline checks and writes a job summary. See the [controlled curl experiment](curl-windows.md) for an example of a build option changing the outcome.

After installing PathMatrix 0.2.0 and preparing two trusted builds, let the process exit code decide the step. Use a fresh report filename on each run.

```yaml
- name: Check two tar builds
  shell: pwsh
  run: |
    python -m pathmatrix check tar --baseline .\old\tar.exe --candidate .\new\tar.exe --report diff.json
    exit $LASTEXITCODE
```

The [complete workflow](../.github/workflows/regression.yml) compares CPython 3.11 and 3.14 on Windows Server 2022 and 2025 on pushes and pull requests. It also checks the known failure and its reverse offline. The optional manual `curl` pair compares the system executable with a [curl for Windows](https://curl.se/windows/) archive pinned by SHA-256. It can legitimately fail. Both pairs propagate the exit code and upload only `diff.json` for seven days, including on failure. Manual dispatch requires the workflow on the default branch.

## Observed results

| Comparison | Paired observations per machine | Outcome |
| --- | ---: | --- |
| [CI, Windows curl 8.21.0 → curl for Windows 8.24.0_4](https://github.com/deshbylight/PathMatrix/actions/runs/52075682896) | 28 | 8 regressions on each server, exit 1 |
| [CI, CPython 3.11 → 3.14 tarfile](https://github.com/deshbylight/PathMatrix/actions/runs/52076171296) | 28 | All passed on both servers, exit 0 |
| Local Windows curl 8.23.0 → curl for Windows 8.24.0_4 | 28 | 8 regressions, exit 1. Reversing the pair gave 8 fixes, exit 0 |
| Local 7-Zip 25.01 → 26.02, tar creation | 28 | All passed, exit 0 |
| Local FFmpeg 6.0 → 9.0.2 | 48 | 40 passes and 8 existing failures, exit 0 |
| Local FFmpeg 4.3.1 without libvmaf → 9.0.2 | 48 attempted pairs | Inconclusive, exit 2 |

On the local system (ACP 1251), direct curl invocations also produced `A.txt` for `Ā.txt`, `cafe.txt` for `café.txt`, `__.txt` for `你好.txt` and `test___.txt` for `test_🎬.txt`. All 56 direct invocations exited zero and wrote the expected bytes. The two servers (ACP 1252) failed the Cyrillic case instead of the accented Latin case. The results describe those particular builds and environments. A change of supplier as well as version prevents attributing the result to the version number alone.
