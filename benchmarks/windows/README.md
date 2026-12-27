# Windows configuration experiment

## Scope and evidence

All observations were made on **one Windows installation**, build 10.0.26300 (UBR 10251), system ACP 1251. The Python runner also measured 1251 with `GetACP`. The operating system, locale, registry settings and user files were left unchanged.

| Python | Target | Runs | PASS | FAIL | Report |
|---|---|---:|---:|---:|---|
| 3.12.2 x64 | System tar 3.8.9 x64 | 28 | 20 | 8 | [native](native-tar.json) |
| 3.13.12 x64 | System tar 3.8.9 x64 | 28 | 20 | 8 | [same tar, different Python](py64-tar.json) |
| 3.13.12 x86 | System tar 3.8.9 x86 | 28 | 20 | 8 | [WOW64](wow64-tar.json) |
| 3.12.2 x64 | FFmpeg 9.0.2 | 48 | 40 | 8 | [native](native-ffmpeg.json) |
| 3.13.12 x86 | FFmpeg 9.0.2 | 48 | 40 | 8 | [WOW64 runner](wow64-ffmpeg.json) |

A [separate Python control](../../tools/direct_tar.py) produced [28 matching observations](direct-tar.jsonl) on x64. These are repeated measurements of the same examples. They do not measure prevalence.

Windows redirects the system directory under [WOW64](https://learn.microsoft.com/en-us/windows/win32/winprog64/file-system-redirector). Hashes were calculated from the file seen by each interpreter. This check matters because the target spelling and reported tar version are the same.

| System executable | SHA-256 |
|---|---|
| Native x64 tar | `a3ac62fd4cdf619a7c53f71ca3fe5fb42f72020975670ff29afe3603f6416a8e` |
| WOW64 x86 tar | `2c9cdeb39c63f99e3348380720e543a284c7fe9f14941842e02df3ad8a4c201f` |
| Same FFmpeg visible to all three interpreters | `589e50b766d251afdf181dd664d40bd94407e200b019989fd7468c7d118a28d0` |

## Verification notes for 0.1.0a2

The local suite passed all 50 tests on each of the three interpreter configurations and on a clean wheel installation with Python 3.12.2 x64. The installed command also reproduced the 28 tar and 48 FFmpeg rows. The offline demo matched 8/8 expectations in each configuration.

The first 3.13 test runs exposed a difference in the JSON decoders. Python 3.12 rejected 1,500 nested arrays while both 3.13 builds reached the frame-count check. The new `json_nesting_limit` reason is consistent across the three runs. Tests cover 64 and 65 levels, a 1,500-level input and brackets inside a JSON string.

The first C# probe failed the ASCII control due to an incorrectly marshalled output buffer. Explicit Unicode marshalling fixed the test program. Those inconclusive attempts were excluded. The initial PowerShell smoke check also truncated a pipe early. All reported runs used complete command output and saved JSON.

## Reproduce the matrix

Use [CPython 3.13.12 Windows embeddings](https://www.python.org/downloads/release/python-31312/) in two separate folders, or use installed interpreters of the matching architecture. The x86 ZIP SHA-256 was `51ec4c741212f9488d678033bd2c8a67fc27cf7d36abffee7cb9f4481c9fb52b`. The x64 ZIP SHA-256 was `76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0`. From the project root, substitute the interpreter locations as needed.

```powershell
.\x64\python.exe -I -B pm.py demo
.\x86\python.exe -I -B pm.py demo
.\x64\python.exe -I -B pm.py run tar --repeat 2 --report local64.json
.\x86\python.exe -I -B pm.py run tar --repeat 2 --report local32.json
python pm.py compare local64.json local32.json
```

Repeat with `ffmpeg` and fresh output names if the filters are available. The [manual CI workflow](../../.github/workflows/windows-observations.yml) requests four independent jobs using Windows Server 2022 and the current Windows runner, each with x86 and x64 Python. It retains a JSON report for each job and accepts detected tool failures as observations. Inspect the OS versions and actual code pages before attributing differences. No hosted job has been run.

## Per-process ACP control

```powershell
python -I -B benchmarks/windows/run_acp.py local-acp
python pm.py compare local-acp/default.json local-acp/en-US.json
python pm.py compare local-acp/default.json local-acp/UTF-8.json
```

This optional experiment requires Windows with the x64 .NET Framework C# compiler and an unused destination. The [harness](run_acp.py) builds three copies of [our own test writer](Writer.cs) in private temporary directories. It invokes the writer to report its [GetACP](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getacp) value. The writer deliberately decodes UTF-8 bytes with [MultiByteToWideChar](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-multibytetowidechar) using CP_ACP and writes fixed sample bytes under the resulting name. The only build variation is the [activeCodePage manifest](https://learn.microsoft.com/en-us/windows/win32/sbscs/application-manifests#activecodepage). Supported settings depend on the Windows version.

The saved reports contain an extra `probe_ansi_code_page` field measured on the writer executable via `--acp`. In ordinary reports `process_ansi_code_page` belongs to Python. It makes no claim about the target process. The older 0.1.0a1 `system_ansi_code_page` was measured with the runner's `GetACP`. Starting with 0.1.0a2 the configured value is read separately from Windows.

| Writer | Measured ACP | Passing rows | Wrong names |
|---|---:|---:|---:|
| [Default](acp/default.json) | 1251 | 12 | 4 |
| [en-US](acp/en-US.json) | 1252 | 12 | 4 |
| [UTF-8](acp/UTF-8.json) | 65001 | 16 | 0 |

The first two reports differ in four output filenames, even though their totals coincide. All four cases pass under UTF-8. These probes are synthetic. Neither system tar nor the installed FFmpeg executable was modified or run under a changed system locale.

## Local setup measurements

[Preparation script](../setup_times.py) · [Raw timings](../setup-times.json) · [Russian analysis](../COMPARISON-RU.md)

Pass `python benchmarks/setup_times.py DOWNLOADS` a folder with the reviewed artifacts. The expected filenames are `atago.zip` ([release](https://github.com/nao1215/atago/releases/tag/v0.33.4), Windows AMD64), `memex-repo.zip` ([pinned GitHub archive](https://codeload.github.com/sainzs/ssainzs-tools/zip/b8c42e92d6772aac5e594bc0f5f0f0ca4a7917c3)) and `scripttest-3.0-py3-none-any.whl` ([PyPI](https://pypi.org/project/scripttest/3.0/#files)). The script checks exact digests before using them. GitHub may repack an archive, so a mismatch requires review. Host Python, Node and local source recipes are prerequisites. Preparation timing ends after a local import or help/version invocation. It excludes downloads and developer authoring time.
