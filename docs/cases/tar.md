# Windows tar can change the name of a valid archive

Windows 10.0.26300, system ANSI code page 1251, system bsdtar 3.8.9, Python 3.12.2. [Recorded observations](windows-tar-0.1.0a1.json) · [Preset](../../examples/tar.toml)

## Reproduce

From the source root, run the following in PowerShell.

```powershell
python .\pm.py plan tar
python .\pm.py run tar --repeat 2 --report tar-test.json
python .\pm.py replay tar --case tar-output-accent
python .\pm.py replay tar --case tar-output-macron
```

Each test creates one `sample.txt` in a new directory. The operation is equivalent to `tar.exe -c -f <name>.tar sample.txt`. PathMatrix inspects the actual directory entries and reads the archive independently with Python's `tarfile`. It checks the single member, its type and its exact bytes.

## Results

| Variable | Stem | Observed outcome | Repetitions |
|---|---|---|---:|
| Output filename | `report`, `my report`, `отчёт` | Exact names and correct content | 6/6 |
| Output filename | `café` | `cafe.tar`, exit 0, correct content | 2/2 |
| Output filename | `Ā` | `A.tar`, exit 0, correct content | 2/2 |
| Output filename | `你好`, `test_🎬` | Exit 1, contents unchecked | 4/4 |
| Working directory | All seven values | Exact `report.tar` and correct content | 14/14 |

A separate direct invocation of the system archiver reproduced both successful writes under changed names. These cases show how an exit-code-only test misses a filename change. The matrix uses empty folders and does not establish overwrite behavior. The exact conversion mechanism and portability to other code pages remain open.

For related upstream context see [libarchive issue 2092](https://github.com/libarchive/libarchive/issues/2092) and [pull request 3643](https://github.com/libarchive/libarchive/pull/3643). This run does not establish the patch status of the Windows binary or identify a new upstream defect.

## Independent check

Run `python -I -B tools/direct_tar.py` from the source root on Windows. The [standalone script](../../tools/direct_tar.py) calls the system executable directly and prints one JSON object per run. It uses no PathMatrix modules.

All [28 direct observations](windows-tar-direct-0.1.0a1.jsonl) matched the PathMatrix report on the same host. The comparison used run number, changed component and stem as keys, then compared the requested name, observed name, exit code, exact match flag and content result.

For a single known regression, a focused script is sufficient. The separate script needs its own loop, fixture, subprocess call, output discovery and archive reader. The general CLI additionally handles bad controls, disagreements across repeats, an unavailable executable, ambiguous output, selected replays and report redaction. These results establish agreement for this dataset. See the [tool comparison](../../benchmarks/COMPARISON-RU.md) and [three archivers on three Windows installations](../windows-archives.md). The time a developer spends learning and integrating a tool remains unmeasured.
