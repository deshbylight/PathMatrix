# Windows tar comparison with atago 0.33.4

**All 28 pass/fail results matched** the [PathMatrix reference](../../docs/cases/windows-tar-0.1.0a1.json), paired by case ID and repetition. Windows 10.0.26300, system ANSI code page 1251, system bsdtar 3.8.9, Python 3.12.2. These are observations from one machine.

## Reproduce

1. Download the [Windows AMD64 ZIP from the official release](https://github.com/nao1215/atago/releases/tag/v0.33.4). The tested archive had SHA-256 `09ae718311f426b7d2ce757b6038170f7c16bf423822784c33d1f78a559c8d2c`. Verify it and extract the executable.
2. Place the executable and both YAML files in a fresh directory. Confirm `tar.exe` resolves to the Windows System32 binary and `python.exe` to a trusted Python installation. The runner writes local state in `.atago`.
3. Run these PowerShell commands in that directory. The last two commands create new report files. Use fresh filenames when repeating.

```powershell
.\atago.exe run --parallel 1 --filter "output-ascii,output-accent" .\tar.atago.yaml
.\atago.exe run --parallel 1 --repeat 2 --report json .\tar.atago.yaml > matrix.json
.\atago.exe run --parallel 1 --report json .\payload.atago.yaml > payload.json
```

[The matrix](tar.atago.yaml) explicitly lists seven output stems and seven working directories. A Python step writes the same LF-terminated input as PathMatrix. The first attempt with atago's native fixture raised a Windows invalid-handle error at `renameat` before either smoke-test command ran in this sandbox. Those setup errors are excluded. The replacement smoke test ran both commands. The cause of the fixture error remains unknown.

## Findings

- [Observed results](results.json) include 20 successful and eight failed iterations. The built-in [changes assertion](https://github.com/nao1215/atago/blob/v0.33.4/schema/atago.schema.json) identified both `café.tar` → `cafe.tar` and `Ā.tar` → `A.tar` at exit 0. CJK and emoji names produced exit 1 and no archive. All working directory cases passed. In this report, atago lists iteration outcomes per case and groups failure details at suite level.
- This matrix tests names and exits only. The [separate two-case control](payload.atago.yaml) creates a real archive with the correct filename and either the intended bytes or a deliberately different same-length payload. Both passed the name and exit checks. An added Python `tarfile` check rejected only the wrong payload. Both suites exited with code 1 as expected here.
- One local run measured 1.94 s to download, 0.17 s to check the hash and extract, 0.29 s for the replacement smoke test, 3.39 s for the 28-iteration matrix, and 0.40 s for the separate control. These are elapsed times, excluding manual authoring and troubleshooting. The suites do different work, so these timings cannot establish comparative speed.
- atago provides the matrix, directory change assertions, filtering, retries and JSON reporting. This recipe supplies each pair, the input setup and the optional content check. PathMatrix provides its own ready-made roles, control handling, archive reader and Windows environment metadata.
