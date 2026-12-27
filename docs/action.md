# PathMatrix GitHub Action

Use this [composite Action](../action.yml) on a Windows runner with PowerShell 7 (`pwsh`) and Python 3.11+ available as `python`. It imports the source at the pinned revision in isolated mode. There is no pip install, package registry lookup or implicit artifact upload.

## Try it in an empty repository

Compare Python's `tarfile` command in two real releases without preparing your own builds. The example creates the test configuration on the runner. It needs no project checkout, custom secrets or artifact uploads.

1. Copy [try-pathmatrix.yml](../.github/workflows/try-pathmatrix.yml) to `.github/workflows/try-pathmatrix.yml` on the default branch of a test repository with GitHub Actions enabled.
2. Open **Actions → Try PathMatrix on Windows → Run workflow** and select that branch.
3. Open the job summary. Expect 28 comparisons across seven names, two path positions and two repetitions. The result shows whether any check that passed on Python 3.11 broke on Python 3.14.

To see a known failure, open the [tagged Action test](https://github.com/deshbylight/PathMatrix/actions/runs/52079803128). It checks the response to a real filename mismatch. The demo workflow above lets failures block the job.

Testing your own CLI? Start with a [small scenario](reference.md#toml-v1) or use the `tar` and `ffmpeg` presets. [Tell us what happened](https://github.com/deshbylight/PathMatrix/issues/new?template=ci-feedback.yml) if you tried it in a real project.

## Compare two executables

This complete workflow assumes the job has two trusted versions at the indicated paths. Prepare the executables and their dependencies in your own build steps or replace the paths. The current directory is the caller's workspace. The Action below is pinned to the [tested implementation](https://github.com/deshbylight/PathMatrix/commit/903ffaafd8fdf1abb6b77a580694ccf69fd7c5b2). This is the commit for [v0.2.0](https://github.com/deshbylight/PathMatrix/releases/tag/v0.2.0).

```yaml
name: Windows filename checks
on: [push, pull_request]
permissions:
  contents: read
jobs:
  compare:
    runs-on: windows-2025
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
        with:
          python-version: '3.13'
      # Prepare the trusted builds here.
      - name: Check tar upgrade
        id: paths
        uses: deshbylight/PathMatrix@903ffaafd8fdf1abb6b77a580694ccf69fd7c5b2
        with:
          scenario: tar
          baseline: .\old\tar.exe
          candidate: .\new\tar.exe
          report: diff.json
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        if: always() && steps.paths.outputs.report-written == 'true'
        with:
          name: pathmatrix-diff
          path: diff.json
          retention-days: 7
          if-no-files-found: error
```

Remove the last step to keep the diff local. Omit `report` to avoid writing a JSON file. The Action always writes counts or a diagnostic to the job summary. The console shows the first 20 regressions. For a runnable example with two installed Python versions, see [our CI](../.github/workflows/regression.yml).

## Compare saved observations offline

Use this step in place of the live comparison. Provide a compatible pair of nonredacted v1 observations in the workspace. Neither executable is needed. Use original observations from `diagnose` or `run`, not diffs.

```yaml
- name: Compare saved PathMatrix reports
  id: paths
  uses: deshbylight/PathMatrix@903ffaafd8fdf1abb6b77a580694ccf69fd7c5b2
  with:
    before-report: baseline.json
    after-report: candidate.json
    report: diff.json
```

## Contract

| Inputs | Meaning |
| --- | --- |
| `scenario`, `baseline`, `candidate` | Required together for a live run. Use `tar`, `ffmpeg` or a trusted TOML scenario and two explicit executable paths. |
| `case`, `repeat` | Optional in live mode only. A case includes its ASCII control. Repeats range from 1 to 20 and default to 2. |
| `before-report`, `after-report` | Required together for offline mode. Omit all live inputs. |
| `report` | Optional new `.json` file in an existing directory. An existing file is never overwritten. |

| Output | Meaning |
| --- | --- |
| `status`, `exit-code` | `PASS` / 0 for no new failure, `FAIL` / 1 for any regression, `INCONCLUSIVE` / 2 for an unreliable comparison. |
| `total`, `regressions`, `fixes`, `existing-failures`, `changed-failures` | Paired observation counts, including repeats. Empty for inconclusive checks. |
| `report-written` | String `true` only if this invocation wrote the requested file. Otherwise `false`. |

Both nonzero results fail the step. Read outputs such as `steps.paths.outputs.regressions` in a subsequent step with `if: always()`. Keep `continue-on-error` disabled for a blocking check. A missing runtime or runner cancellation may prevent any output. A failed ASCII control, unstable repeats, unreadable reports and mixed input modes cannot yield a passing verdict.

Only run trusted executables and configurations. Use a disposable runner with minimal permissions and no secrets for untrusted changes. Never use `pull_request_target` to run a contributor's build in a privileged context. Custom TOML files can invoke arbitrary commands. Review reports before uploading them. Only upload the selected JSON.

## Verification

A [Windows consumer test](https://github.com/deshbylight/PathMatrix/actions/runs/52079803128) loaded the Action by its `v0.2.0` tag, with the caller's files in a subdirectory containing spaces. It verified eight new failures with the candidate curl build, eight fixes with the pair reversed, an absent executable and an offline comparison. The harness explicitly expects failures in two steps and checks their actual outcomes and outputs. The normal live check in [the project workflow](../.github/workflows/regression.yml) propagates the exit code.

See [comparison rules](regressions.md) and [the controlled curl experiment](curl-windows.md).
