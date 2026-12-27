# PathMatrix 0.1.0rc1 · Windows CLI output diagnostics

A command can succeed and produce the right bytes under the wrong filename. This release candidate lets two people check the same output paths on Windows and compare the results offline.

## Try it

On Windows x64 without Python, extract the complete `pathmatrix-0.1.0rc1-windows-x64.zip` and double-click `Diagnose-Tar.cmd`. Read `START.txt` before use. The Windows-only kit includes unmodified CPython 3.14.11. Users and redistributors must agree to the applicable Microsoft Distributable Code conditions in `runtime/LICENSE.txt` before use or redistribution.

With Python 3.11 or newer, download `pathmatrix.pyz` from this release. In PowerShell, run these commands from its directory.

```powershell
python .\pathmatrix.pyz diagnose tar
python .\pathmatrix.pyz review pathmatrix-tar.json
```

The tool creates synthetic inputs, checks the system archiver and writes a new local JSON file. Review the file and decide whether to share it. There are no automatic uploads. For an FFmpeg build with libvmaf and psnr, substitute `ffmpeg` for `tar`.

Save a second person's reviewed report as `other.json` and compare the two files.

```powershell
python .\pathmatrix.pyz compare pathmatrix-tar.json other.json
```

Check the failure counts even if the command reports zero differences. Two machines can reproduce exactly the same problem.

## Changes since alpha 2

- Fixed diagnostic profiles include ASCII controls, separate filename and working directory checks, and two repetitions.
- Offline review checks the allowed fields, synthetic names and completeness of the matrix. The numeric version fields exclude free-form local build suffixes.
- Comparisons show changed filenames and environment values for two reviewed diagnostics. Earlier v1 reports remain usable with `compare`.

## Limitations and feedback

Results depend on the exact binary and environment. The alpha observations and the local release rehearsals used a single Windows installation. The reported code pages belong to Windows and the Python runner. The tested program can use a different code page. A file with an unrecognized name is redacted and blocks exact comparison.

A reviewed report from another Windows build is particularly useful. Please include only the case ID, expected and actual synthetic names, status, tool version and code page information you agree to share. Private files and raw machine logs are unnecessary.
