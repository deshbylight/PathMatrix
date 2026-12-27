# Can a UTF-8 manifest preserve Windows archive names?

On one Windows x64 machine with system ANSI code page 1251, stock bsdtar 3.8.12 wrote `A.tar` for `Ā.tar` and exited 0. Relinking the same object files with `activeCodePage` set to `UTF-8` preserved the macron. **The number of passing checks rose from 20/28 to 28/28.**

The macron case is already documented in [libarchive issue 2092](https://github.com/libarchive/libarchive/issues/2092). This experiment tests the manifest in [pull request 3643](https://github.com/libarchive/libarchive/pull/3643/files) against the [3.8.12 release](https://github.com/libarchive/libarchive/releases/tag/v3.8.12). It covers **creating** archives on one machine. Extraction, the PR's test suite and the Windows inbox version of tar are outside this comparison.

## What changed on disk

Each command ran in a new directory with a synthetic `sample.txt`. The only variable for the rows below was the output filename. For each file that appeared, Python's `tarfile` independently checked that the archive contained exactly one regular member named `sample.txt` with the original bytes.

| Requested archive | Stock result | With the UTF-8 manifest |
|---|---|---|
| `report.tar` | Exact, exit 0 | Exact, exit 0 |
| `my report.tar` | Exact, exit 0 | Exact, exit 0 |
| `отчёт.tar` | Exact, exit 0 | Exact, exit 0 |
| `Ā.tar` | `A.tar`, exit 0, correct contents | Exact, exit 0 |
| `café.tar` | `cafe.tar`, exit 0, correct contents | Exact, exit 0 |
| `你好.tar` | No archive, exit 1 | Exact, exit 0 |
| `test_🎬.tar` | No archive, exit 1 | Exact, exit 0 |

All seven working-directory cases passed on both builds. PathMatrix repeated each case twice per build. Four changed names therefore account for eight fixes. Reversing the comparison detected all eight regressions. In a separate check, direct Python subprocess calls confirmed all seven output observations per build.

| Baseline → candidate | Unchanged passes | Fixes | Regressions | PathMatrix exit |
|---|---:|---:|---:|---:|
| [Stock → UTF-8](../benchmarks/windows/bsdtar-utf8.json) | 20 | 8 | 0 | 0 |
| [UTF-8 → stock](../benchmarks/windows/bsdtar-stock.json) | 20 | 0 | 8 | 1 |

The linked files are comparison results. They record case IDs, outcomes, exit codes and binary hashes. The table above includes names observed directly on disk. Neither executable exposed a file version to PathMatrix. Both identified themselves as `bsdtar 3.8.12 - libarchive 3.8.12` with `--version`.

## Build the two variants

We used Windows 10.0.26300, MSVC 19.51.36248.0 x64, Windows SDK 10.0.26100.0, CMake 4.3.1, Ninja and Python 3.12.2 x64. The system and parent Python process reported ANSI code page 1251. The manifest controls the [child process code page](https://learn.microsoft.com/en-us/windows/apps/design/globalizing/use-utf8-code-page). No system locale setting was changed.

Start in a new directory in a Visual Studio x64 developer PowerShell with CMake, Ninja, tar and `mt.exe` on PATH. Use a fresh Python environment for the last step. Review the upstream source before building it.

```powershell
$archive = 'libarchive-3.8.12.tar.xz'
$url = 'https://github.com/libarchive/libarchive/releases/download/v3.8.12/libarchive-3.8.12.tar.xz'
Invoke-WebRequest $url -OutFile $archive
if ((Get-FileHash $archive).Hash -ne 'eee4c0cd98fd69ca77fa1d8aaca8fc5ecbb93551f3f577ab4fa81cee86faa950') { throw 'Archive digest' }
tar.exe -xf $archive
if ($LASTEXITCODE) { throw 'Unpack failed' }
$src = 'libarchive-3.8.12'
$off = 'TEST CPIO CAT UNZIP INSTALL OPENSSL MD LIBB2 LZ4 LZMA ZSTD ZLIB BZip2 LIBXML2 BSDXML EXPAT PCREPOSIX PCRE2POSIX ICONV'.Split(' ') | ForEach-Object { "-DENABLE_$_=OFF" }
cmake -S $src -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_TRY_COMPILE_CONFIGURATION=Release @off
if ($LASTEXITCODE) { throw 'Configure failed' }
cmake --build build --target bsdtar -j 4
if ($LASTEXITCODE) { throw 'Stock build failed' }
Copy-Item build\bin\bsdtar.exe stock.exe
```

Edit only `libarchive-3.8.12\tar\bsdtar.exe.manifest`. Replace its `windowsSettings` block with the following. The resulting file matched the [proposed manifest at 55acdc3](https://github.com/libarchive/libarchive/blob/55acdc3d545b57a8303b2c2be09d34427f676888/tar/bsdtar.exe.manifest) after normalizing line endings.

```xml
    <windowsSettings xmlns:ws2="http://schemas.microsoft.com/SMI/2016/WindowsSettings"
                     xmlns:ws3="http://schemas.microsoft.com/SMI/2019/WindowsSettings">
      <ws2:longPathAware>true</ws2:longPathAware>
      <ws3:activeCodePage>UTF-8</ws3:activeCodePage>
    </windowsSettings>
```

Rebuild in the same directory. Ninja ran just one linking step. Inspect the **embedded** manifests. Both should have `longPathAware` enabled. Only `utf8.exe` should contain `activeCodePage` set to `UTF-8`.

```powershell
cmake --build build --target bsdtar -j 4
if ($LASTEXITCODE) { throw 'Relink failed' }
Copy-Item build\bin\bsdtar.exe utf8.exe
mt.exe -nologo "-inputresource:stock.exe;#1" "-out:stock.xml"
if ($LASTEXITCODE) { throw 'Stock manifest' }
mt.exe -nologo "-inputresource:utf8.exe;#1" "-out:utf8.xml"
if ($LASTEXITCODE) { throw 'UTF-8 manifest' }
Select-String -Path stock.xml,utf8.xml -Pattern 'longPathAware|activeCodePage'
```

## Check both directions

```powershell
python -m pip install "pathmatrix==0.2.0"
python -m pathmatrix check tar --baseline .\stock.exe --candidate .\utf8.exe --report improved.json
$LASTEXITCODE
python -m pathmatrix check tar --baseline .\utf8.exe --candidate .\stock.exe --report reverse.json
$LASTEXITCODE
```

To verify the macron case directly, run this script from the directory containing the two executables. Save it as `check_macron.py` and run `python check_macron.py`.

```python
from pathlib import Path
import subprocess
import tarfile
import tempfile

for exe in ("stock.exe", "utf8.exe"):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        data = b"example for tar\n"
        (folder / "sample.txt").write_bytes(data)
        run = subprocess.run([Path(exe).resolve(), "-c", "-f", "\u0100.tar",
                              "sample.txt"], cwd=folder, timeout=20)
        files = [p for p in folder.iterdir() if p.name != "sample.txt"]
        print(exe, run.returncode, ascii([p.name for p in files]))
        if len(files) != 1:
            raise RuntimeError("Expected one archive")
        with tarfile.open(files[0]) as archive:
            items = archive.getmembers()
            assert len(items) == 1 and items[0].isfile()
            assert items[0].name == "sample.txt"
            assert archive.extractfile(items[0]).read() == data
```

On this host the script printed the following names. Results may differ on other Windows versions or system code pages.

```text
stock.exe 0 ['A.tar']
utf8.exe 0 ['\u0100.tar']
```
