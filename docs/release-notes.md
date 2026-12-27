# PathMatrix 0.2.0 · Compare two Windows CLI builds

A CLI can return zero and write the right bytes under the wrong name. PathMatrix runs the same cases against two executables, checks the directory entries and file contents, and tells CI when a previously passing case fails.

In a [Windows Server 2022 and 2025 experiment](https://github.com/deshbylight/PathMatrix/actions/runs/52075682896), replacing the system curl with a different distribution changed four output names on each server. Both runs caught eight regressions across two repeats. Each affected invocation of curl reported success. These results apply to the tested builds and environments.

## Compare two executables

On Windows with Python 3.11 or newer, install the package, then substitute your own paths to trusted tar builds.

```powershell
python -m pip install "pathmatrix==0.2.0"
python -m pathmatrix check tar --baseline .\old\tar.exe --candidate .\new\tar.exe --report diff.json
```

- **0** means no new failures. The report counts fixes and existing failures separately.
- **1** means at least one passing case broke. Other fixes cannot offset it.
- **2** means the result is unreliable. Check missing tools, failed ASCII controls and inconsistent repeats.

Use `--case` to focus on one case and its control. Use `--json` for a machine-readable diff. Each repeat counts separately. The live comparison records executable hashes and available numeric versions. Paths, command arguments and custom scenario names stay out of the diff. Choose a new report filename each time.

## Run the GitHub Action

The [Action guide](https://github.com/deshbylight/PathMatrix/blob/main/docs/action.md) covers live runs, offline reports and outputs. In a [controlled experiment](https://github.com/deshbylight/PathMatrix/blob/main/docs/curl-windows.md) we reproduced the filename change by toggling Unicode support in two builds of curl 8.24.0.

Add this step to a Windows job with Python 3.11+ on PATH and both trusted builds available. The Action runs directly from its repository without a pip install.

```yaml
- name: Check tar upgrade
  uses: deshbylight/PathMatrix@v0.2.0
  with:
    scenario: tar
    baseline: .\old\tar.exe
    candidate: .\new\tar.exe
```

The Action blocks the step on a regression or an unreliable comparison. For reproducible deployments, pin the Action to the full reviewed commit SHA.

## Upgrade from 0.1.0rc1

`diagnose` and `review` still support collecting and inspecting local reports. For two compatible saved v1 observations, run an offline comparison with the new regression policy.

```powershell
python -m pathmatrix compare before.json after.json --fail-on regression --json
```

Without `--fail-on regression`, `compare` still reports changes in either direction with exit 1. Keep the original observations. A diff cannot serve as input to another comparison.

## Downloads and limitations

Verify each downloaded file against `SHA256SUMS.txt`. With Python 3.11+ you can use `python .\pathmatrix.pyz` in place of `python -m pathmatrix`. The source ZIP includes the scenarios, tests and Action. The optional Windows x64 kit bundles CPython 3.14.11. Extract it completely and read `START.txt` and `runtime\LICENSE.txt`, including the applicable Microsoft Distributable Code conditions.

Use only trusted programs and scenarios. Each runs with the permissions of your account or CI runner. Review reports before sharing. Build flags, dependencies and Windows code page settings can affect outcomes. A comparison identifies the changed behavior. Establishing its cause requires a separate investigation.
