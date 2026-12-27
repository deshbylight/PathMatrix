# Releasing PathMatrix 0.2.0

This checklist covers release preparation and the later publication steps. The build scripts work locally. Only an authorized manual dispatch of [publish.yml](../.github/workflows/publish.yml) on tag `v0.2.0` can upload this build through the workflow.

## Rebuild locally on Windows

Use a clean checkout of the exact commit intended for the release. Verify that `pyproject.toml`, `src/pathmatrix/__init__.py`, the portable instructions and the publishing workflow agree on version `0.2.0`. Review `action.yml` and the files under `docs`, `tests`, `examples`, `tools`, `.github`, `src` and `benchmarks`. Use a fresh Python 3.11+ environment. The builder stages the sources and builds the wheel from the source distribution. Give it a new output directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install "setuptools>=77" wheel build twine
.\.venv\Scripts\python.exe -B tools\build_release.py dist
```

For the optional Windows x64 kit, obtain the [official CPython 3.14.11 embeddable x64 package](https://www.python.org/downloads/release/python-31411/). Run this command instead of the last one above.

```powershell
.\.venv\Scripts\python.exe -B tools\build_release.py dist --runtime .\python-3.14.11-embed-amd64.zip
```

The builder checks the runtime digest against the reviewed value in `tools/package_portable.py`. It includes all 37 files of that distribution unchanged plus PathMatrix modules and two launchers. Check `runtime\LICENSE.txt` and [the portable notice](PORTABLE.txt). The MIT license covers the project code. Third-party terms continue to apply to the bundled runtime. Before distributing the optional kit, confirm compliance with its license and the Microsoft Distributable Code conditions. If those terms are unresolved, distribute the Python-only options and leave the runtime kit local. The ZIP as a whole is unsigned.

| File | Destination and purpose |
|---|---|
| `pathmatrix-0.2.0-py3-none-any.whl` | Python wheel for PyPI and offline installation |
| `pathmatrix-0.2.0.tar.gz` | Source distribution for PyPI, including examples, tests and docs |
| `pathmatrix-0.2.0-source.zip` | Browse or run the project directly from a checkout-style folder |
| `pathmatrix.pyz` | Standalone CLI requiring Python 3.11+, no pip installation |
| `pathmatrix-0.2.0-windows-x64.zip` | Optional offline reporter kit with Python |
| `SHA256SUMS.txt` | SHA-256 digests of the files included in this build |

Only the wheel and source distribution belong on PyPI. The wheel contains the CLI, presets, license and metadata. The other archives and the checksum list are candidate release assets. If an asset is omitted from a release, generate the checksum list for the actual published set.

## Check the release

The builder runs `twine check --strict`, verifies the source distribution against the included project files, cross-checks wheel modules and presets, and tests archive integrity. Keep the previous builds and their manifests. Confirm both source archives include `action.yml`, its implementation and all scenario files referenced by CI. Compare the source ZIP with the reviewed commit, including the complete list of tracked files.

```powershell
Get-FileHash .\dist\* -Algorithm SHA256
Get-Content .\dist\SHA256SUMS.txt
python -m venv verify
.\verify\Scripts\python.exe -m pip install --no-index --no-deps .\dist\pathmatrix-0.2.0-py3-none-any.whl
.\verify\Scripts\python.exe -I -m unittest discover -s tests -v
.\verify\Scripts\pathmatrix.exe demo
python .\dist\pathmatrix.pyz diagnose tar --report local.json
python .\dist\pathmatrix.pyz review local.json
$good = 'benchmarks/windows/acp/UTF-8.json'
$bad = 'benchmarks/windows/acp/default.json'
.\verify\Scripts\pathmatrix.exe compare $good $bad --fail-on regression
if ($LASTEXITCODE -ne 1) { throw 'Regression missed' }
.\verify\Scripts\pathmatrix.exe compare $bad $good --fail-on regression
if ($LASTEXITCODE -ne 0) { throw 'Fix blocked' }
.\verify\Scripts\pathmatrix.exe compare $bad $good
if ($LASTEXITCODE -ne 1) { throw 'Default comparison changed' }
```

Check each listed digest. A local checksum detects a mismatch relative to that list. A recipient needs a trusted source for the digest. A successful detector self-test reports eight matched cases. An observed command failure gives diagnostic exit 1 and can be useful evidence.

1. Extract the Windows kit to a fresh writable folder with spaces and non-ASCII characters. Start `Diagnose-Tar.cmd`. For FFmpeg use a trusted installation with both required filters. Confirm a repeat launch preserves the original file.
2. Transfer only the reviewed JSON as `other.json`. Run `python dist\pathmatrix.pyz review other.json` and `python dist\pathmatrix.pyz compare local.json other.json`. A return of 0 can mean identical failures. Confirm a mismatch with the [controlled report pair](../benchmarks/windows/README.md).
3. Confirm a missing executable yields a reviewable report and an inconclusive verdict. Confirm redactions, extra fields, mismatched profiles and incomplete rows cannot pass as a clean comparison.
4. Review the [terminal recording](diagnose.cast), [issue form](../.github/ISSUE_TEMPLATE/windows-report.yml), [security guidance](../SECURITY.md) and documentation. Do not include raw system logs, private reports or local build folders.
5. Run the [two-build tests](regressions.md) using the installed wheel, zipapp, extracted source ZIP and, when included, the portable kit. Check for matching results, including the known failure, reverse comparison and an unavailable executable. Confirm existing reports are preserved.
6. On the exact commit, review the [Python matrix](../.github/workflows/test.yml) and [Windows regression jobs](../.github/workflows/regression.yml). Verify [the Action](action.md) with a passing pair, a regression and an unreliable input. Inspect the step outcomes and outputs independently. A passing harness that expects a failure can conceal a wrong exit code. Check the actual OS build and code page for each report.

## Publication after approval

The manual archive study in `archive-check.yml` deliberately pins the historical 0.1.0rc1 wheel and digest for reproducibility. Use the checks above to verify the new build.

1. Check the release notes, license, distribution rights, private reporting channel and package URLs. Verify that the tag, GitHub release and [PyPI version](https://pypi.org/pypi/pathmatrix/json) are available for this release. If a partial publication already exists, reconcile its files with the reviewed manifest before proceeding. Never replace a published tag or distribution.
2. Land the reviewed changes on the default branch. If the commit or release text changes, repeat the build and verification on the final commit. Keep its SHA and manifest together. Check the existing Trusted Publisher on the PyPI project `pathmatrix` for `deshbylight/PathMatrix`, workflow `publish.yml` and environment `pypi`. Restrict the GitHub environment to the exact release tag `v0.2.0`, preserving other protections. A rule for the previous tag alone blocks the new deployment.
3. Tag that exact commit `v0.2.0`. Verify the tag resolves to the recorded SHA. Tagging also makes the root Action addressable. Test it from a consumer workflow using the tag and a trusted fixture. Check the results before announcing it.
4. Create the GitHub release using the [draft notes](release-notes.md), adjusted to match the supplied assets. Attach the reviewed files and `SHA256SUMS.txt`. Download them again and check every digest against the local manifest.
5. Dispatch [publish.yml](../.github/workflows/publish.yml) explicitly on the tag `v0.2.0`. Supply the output of `(Get-FileHash .\dist\SHA256SUMS.txt -Algorithm SHA256).Hash.ToLowerInvariant()` as `manifest_sha256`. The read-only job verifies the manifest and the two distributions. Only the publishing job has OIDC permission.
6. Download the wheel and source distribution from PyPI. Confirm their hashes, project metadata and provenance. Repeat installation in a clean environment with `python -m pip install --no-cache-dir "pathmatrix==0.2.0"`. Run the demo and regression checks. Record the links and digests for the published artifacts.
