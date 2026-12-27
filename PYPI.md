# PathMatrix for Windows

A CLI can return zero, produce a valid file and still get its name wrong. PathMatrix checks the exit code, the actual directory entry and file content independently. It uses synthetic inputs and runs entirely on the local computer.

## Compare two builds (0.2.0)

For CI, the [PathMatrix GitHub Action](https://github.com/deshbylight/PathMatrix/blob/main/docs/action.md) runs a live comparison or checks two saved reports without installing a package.

Use the same scenario with two trusted executables. For example, replace the paths below with two builds of tar.

```powershell
pathmatrix check tar --baseline .\old\tar.exe --candidate .\new\tar.exe --report diff.json
```

Exit 1 blocks a new failure, even when another case was fixed. Exit 2 means the result is unreliable and also blocks CI. Exit 0 means no new failures. For compatible v1 observations saved earlier, use `pathmatrix compare old.json new.json --fail-on regression --json`.

## Quick start

[Source and examples](https://github.com/deshbylight/PathMatrix) · [Report a compatibility issue](https://github.com/deshbylight/PathMatrix/issues/new/choose) · [Downloads for Windows](https://github.com/deshbylight/PathMatrix/releases)

Use Windows and Python 3.11 or newer. The package has no third-party runtime dependencies. The first command checks the detector itself. The second runs the system archiver and saves a new report.

```powershell
pathmatrix demo
pathmatrix diagnose tar
pathmatrix review pathmatrix-tar.json
```

A recorded example on Windows with system ANSI code page 1251 and bsdtar 3.8.9 was `café.tar` written as `cafe.tar`. The archive contained the expected bytes and the process returned zero. Other versions or environments may pass all cases.

## Compare two computers

Ask the other person to run the same diagnostic, review their JSON and decide whether to share it. There are no automatic uploads. Save their copy as `other.json`. Run this command where you have both files.

```powershell
pathmatrix compare pathmatrix-tar.json other.json
```

For `diagnose`, exit 0 means the checks passed, 1 means a failure was observed, and 2 means the result is inconclusive or there was an error. For `compare`, 0 means the same outcomes, 1 means differences, and 2 means the reports cannot reliably be compared. A repeated failure counts as agreement.

## Other checks

- `pathmatrix diagnose ffmpeg` needs a trusted FFmpeg build on PATH with the libvmaf and psnr filters. No media file is required.
- `pathmatrix plan tar` previews cases. `pathmatrix replay tar --case tar-output-accent` runs one case with an ASCII control.
- The advanced `run` command supports local TOML scenarios. Run only trusted configurations and executables. Programs run with your permissions.

A diagnostic includes OS and Python versions, bitness, code page numbers, numeric tool versions, synthetic names, status codes and timings. Read the report before sharing. A successful field check cannot prove the identity of the sender.

Licensed under MIT.
