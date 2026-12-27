# Windows tar returned 0 and wrote the wrong filename

A build script asks for `Ā.tar`, receives a successful exit code and hands that path to the next step. The archive exists on disk as `A.tar`. The next step cannot open the requested path. Checking the exit code or even reading the only archive in the directory misses the change.

We reproduced this with Windows tar 3.8.9 on three Windows installations. Python's `tarfile` CLI and `cmake -E tar` preserved the name in the same experiment. The filenames look similar. Their first characters are U+0100 and U+0041.

[Run logs and summaries](https://github.com/deshbylight/PathMatrix/actions/runs/52072260993) · [Tested workflow](https://github.com/deshbylight/PathMatrix/blob/dccb6e56cb1826c767e21a7d6dc9f400adc20a60/.github/workflows/archive-check.yml) · [PathMatrix 0.1.0rc1](https://pypi.org/project/pathmatrix/0.1.0rc1/)

## Reproduce the smallest case with plain Python

Save this as `check_name.py` and run `python check_name.py` on Windows with Python 3.11+. The test uses an empty temporary directory for each name, so it cannot tell us what would happen if the other filename already existed.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import tarfile

tar = Path(os.environ["SystemRoot"]) / "System32" / "tar.exe"
payload = b"PathMatrix sample\n"

for requested in ("report.tar", "\u0100.tar"):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "sample.txt"
        source.write_bytes(payload)
        proc = subprocess.run(
            [tar, "-c", "-f", requested, source.name], cwd=folder, timeout=15
        )
        outputs = [p for p in folder.iterdir() if p != source]
        print("exit", proc.returncode, "expected", ascii(requested),
              "found", [ascii(p.name) for p in outputs])
        if proc.returncode == 0 and len(outputs) == 1:
            with tarfile.open(outputs[0], "r:") as archive:
                members = archive.getmembers()
                valid = (len(members) == 1 and members[0].isfile()
                         and members[0].name == "sample.txt"
                         and archive.extractfile(members[0]).read() == payload)
                print("exact name", outputs[0].name == requested, "content", valid)
```

On the local test machine the ASCII control passed. For the second archive, Python printed `exact name False content True`. The [full direct test](../tools/direct_tar.py) agreed with PathMatrix on all 28 local tar observations across both positions and both repetitions.

## Change one path component at a time

The filename test changes the requested output while the working directory uses an ASCII name. The directory test changes the last component of the working directory and always requests `report.tar`. Each command receives a generated `sample.txt`. The check expects one archive containing that single regular file and its original bytes.

Three programs × seven stems × two positions × two repetitions gives **84 executions per installation**. The table counts executions, including repeats. All three are project-run experiments.

| Windows build | System ACP | Python | CMake | Windows tar passed | Python tarfile passed | CMake passed |
|---|---:|---|---|---:|---:|---:|
| Local 26300 | 1251 | 3.12.2 | 4.3.1 | 20/28 | 28/28 | 28/28 |
| [Server 2022, 20348](https://github.com/deshbylight/PathMatrix/actions/runs/52072260993/job/161009565575) | 1252 | 3.13.17 | 3.31.6 | 20/28 | 28/28 | 28/28 |
| [Server 2025, 26100](https://github.com/deshbylight/PathMatrix/actions/runs/52072260993/job/161009565238) | 1252 | 3.13.17 | 4.5.0 | 20/28 | 28/28 | 28/28 |

**Why compare individual cases?** Each Windows tar run had eight failures. Their meanings changed.

| Requested name | Local result | Both hosted systems |
|---|---|---|
| `report.tar` | Exact, exit 0 | Exact, exit 0 |
| `Ā.tar` | `A.tar`, exit 0 | `A.tar`, exit 0 |
| `café.tar` | `cafe.tar`, exit 0 | Exact, exit 0 |
| `отчёт.tar` | Exact, exit 0 | Exit 1 |
| `你好.tar` and `test_🎬.tar` | Exit 1 | Exit 1 |

All wrong-name results passed the payload check. The name with a space and every working-directory case passed. The two changed stems, repeated twice, explain the four differences in [the two-computer example](../README.md#compare-two-computers).

The system ANSI code page (ACP) is one recorded difference. Windows builds and program versions also varied. The experiment cannot isolate a cause, measure how often this happens in the wild or establish the status of an upstream fix. See [the original tar investigation](cases/tar.md) for related libarchive work.

## Run the three-way check

Use Windows PowerShell or PowerShell 7 in a fresh writable folder with Python 3.11+ and CMake on PATH. Use trusted installations. Save this UTF-8 file as `archives.toml`.

```toml
version = 1
values = ["report", "my report", "café", "отчёт", "你好", "test_🎬", "Ā"]
timeout = 15

[[scenarios]]
name = "tar"
program = "tar"
args = ["-c", "-f", "{output}", "sample.txt"]
suffix = ".tar"
check = "tar"
fixture = true

[[scenarios]]
name = "python-tarfile"
program = "python"
args = ["-I", "-B", "-m", "tarfile", "-c", "{output}", "sample.txt"]
suffix = ".tar"
check = "tar"
fixture = true

[[scenarios]]
name = "cmake-tar"
program = "cmake"
args = ["-E", "tar", "cf", "{output}", "--format=gnutar", "sample.txt"]
suffix = ".tar"
check = "tar"
fixture = true
```

```powershell
python -m pip install "pathmatrix==0.1.0rc1"
cmake --version
python -m pathmatrix plan archives.toml --repeat 2
python -m pathmatrix run archives.toml --repeat 2 --report observations.json
```

A failure with a valid control returns 1. Exit 2 requires investigation. Look at the case rows before deciding whether a build should fail. The custom `run` report redacts custom program names and paths. It is separate from the fixed `diagnose` reports used by `review`. Exact offline comparison requires compatible, unredacted observations.

## Use this in your own CI

Copy [archive-check.yml](../.github/workflows/archive-check.yml) into `.github/workflows/`. It uses a manual trigger, the published wheel pinned by SHA-256, two Windows images and no checkout. Run it from Actions. Inspect each job summary and the individual cases. A green check means that the experiment produced usable observations. An unexpected filename can still appear in the summary.

The sample tests three installed programs. For your own binary, build or install your trusted executable first, adapt the [minimal scenario](reference.md#toml-v1) and change the scenario mapping and expected counts in the summary. Keep an ASCII control. Start by collecting results and agree on expected behavior before enforcing failures. A custom scenario executes commands with the job's permissions.

## Can you reproduce the name change?

A Windows system with a different code page or a newer tar build would add useful evidence. Run the [two-case check](../README.md#try-it-on-windows) and share the synthetic name, result and tool version through the [Windows report form](https://github.com/deshbylight/PathMatrix/issues/new?template=windows-report.yml). Passing results are welcome. Keep local paths and raw logs private.
