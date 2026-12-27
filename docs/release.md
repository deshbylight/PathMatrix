# Releasing PathMatrix 0.1.0rc1

This checklist records the previous release. For the 0.2.0 development build, use the local build command below with an empty destination and verify all five new artifacts. Run the [two-build checks](regressions.md) from the installed wheel and portable package. The publication workflow is still pinned to the earlier tag.

This is a release candidate. Build and verify it locally before creating a tag. Nothing in the local build scripts publishes anything.

## Rebuild locally on Windows

Use a fresh Python 3.11+ environment with the packaging tools below. The release builder uses a staging directory and delegates the wheel build to the generated source distribution. It requires a new output directory. Review every file under `docs`, `tests`, `examples`, `tools`, `.github`, `src` and `benchmarks` before building.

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
| `pathmatrix-0.1.0rc1-py3-none-any.whl` | Python wheel for PyPI and offline installation |
| `pathmatrix-0.1.0rc1.tar.gz` | Source distribution for PyPI, including examples, tests and docs |
| `pathmatrix-0.1.0rc1-source.zip` | Browse or run the project directly from a checkout-style folder |
| `pathmatrix.pyz` | Standalone CLI requiring Python 3.11+, no pip installation |
| `pathmatrix-0.1.0rc1-windows-x64.zip` | Optional offline reporter kit with Python |
| `SHA256SUMS.txt` | SHA-256 digests of the files included in this build |

Only the wheel and source distribution belong on PyPI. The wheel contains the CLI, presets, license and metadata. The other archives and the checksum list are candidate release assets. If an asset is omitted from a release, generate the checksum list for the actual published set.

## Check the release

The builder runs `twine check --strict`, verifies the source distribution against the included project files, cross-checks the wheel modules and presets, and tests archive integrity. Use the original build directory for the following checks. Work in a new directory for each run. Keep both release pairs from the preceding alpha versions for rollback.

```powershell
Get-FileHash .\dist\* -Algorithm SHA256
Get-Content .\dist\SHA256SUMS.txt
python -m venv verify
.\verify\Scripts\python.exe -m pip install --no-index .\dist\pathmatrix-0.1.0rc1-py3-none-any.whl
.\verify\Scripts\python.exe -I -m unittest discover -s tests -v
.\verify\Scripts\pathmatrix.exe demo
python .\dist\pathmatrix.pyz diagnose tar --report local.json
python .\dist\pathmatrix.pyz review local.json
```

Check each listed digest. A local checksum detects a mismatch relative to that list. A recipient needs a trusted source for the digest. A successful detector self-test reports eight matched cases. An observed command failure gives diagnostic exit 1 and can be useful evidence.

1. Extract the Windows kit to a fresh writable folder with spaces and non-ASCII characters. Start `Diagnose-Tar.cmd`. For FFmpeg use a trusted installation with both required filters. Confirm a repeat launch preserves the original file.
2. Transfer only the reviewed JSON as `other.json`. Run `python dist\pathmatrix.pyz review other.json` and `python dist\pathmatrix.pyz compare local.json other.json`. A return of 0 can mean identical failures. Confirm a mismatch with the [controlled report pair](../benchmarks/windows/README.md).
3. Confirm a missing executable yields a reviewable report and an inconclusive verdict. Confirm redactions, extra fields, mismatched profiles and incomplete rows cannot pass as a clean comparison.
4. Review the [terminal recording](diagnose.cast), [issue form](../.github/ISSUE_TEMPLATE/windows-report.yml), [security guidance](../SECURITY.md) and documentation. Do not include raw system logs, private reports or local build folders.
5. The manual [Windows observations workflow](../.github/workflows/windows-observations.yml) requires a hosted repository. Review the actual OS build and ACP on each job. Local runs on one installation do not establish portability to an independent Windows installation.

## Public steps requiring the owner

- Confirm the repository owner, distribution rights, license and private reporting channel. Verify the project and issue URLs in the package metadata before rebuilding.
- Check [PyPI naming restrictions](https://docs.pypi.org/project-management/choosing-a-name/) and the [project API](https://pypi.org/pypi/pathmatrix/json) again. A missing listing does not reserve the name. Other software already uses the name PathMatrix, so keep the Windows CLI testing description prominent.
- With explicit publication approval, push the reviewed repository and run the Windows tests, including the manual workflow. Review the results before tagging the exact tested commit `v0.1.0rc1`. Create a GitHub **pre-release** using [the draft notes](release-notes.md).
- On the first upload, configure a [pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) on PyPI for project `pathmatrix`, owner `deshbylight`, repo `PathMatrix`, workflow `publish.yml` and environment `pypi`. Restrict this GitHub environment to the reviewed release tag.
- Dispatch [the publishing workflow](../.github/workflows/publish.yml) on tag `v0.1.0rc1` with the lowercase SHA-256 digest of the local `SHA256SUMS.txt` file. The first job verifies the released distributions. Only the separate publishing job can request an OIDC token. For a new release, update the version, tag and environment rule first.
- After publication, download the real artifacts and compare digests. Repeat installation from the channel in a clean environment with `python -m pip install "pathmatrix==0.1.0rc1"`. Run the demo and the two-party transfer check. Treat a failed upload or mismatched asset as unresolved until verified. Never overwrite published versions.
