# Why two builds of curl 8.24.0 wrote different filenames on Windows

Requesting `Ā.txt` produced `A.txt` with the expected bytes and exit code 0. On the Windows host we tested, changing **only the curl build option `ENABLE_UNICODE`** reproduced the failure and removed it again. The version number alone cannot predict this behavior.

## The controlled test

The [recorded JSON](../benchmarks/windows/curl-unicode.json) contains the four executable hashes, markers, effective names, observed directory entries, extra controls and comparison counts.

We used the same [curl 8.24.0 source archive](https://curl.se/download/curl-8.24.0.tar.xz), MSVC 19.51.36248.0, x64, Ninja, Schannel and Windows 10.0.26300 with ANSI code page 1251. The source SHA-256 matched the [upstream release asset](https://github.com/curl/curl/releases/tag/curl-8_24_0). Every invocation copied the same synthetic local file. No HTTP request was needed for any filename check.

| Build | `Unicode` in `curl -V` | Correct observations |
| --- | --- | ---: |
| 8.24.0, MSVC, `ENABLE_UNICODE=ON` | Yes | 28/28 |
| 8.24.0, MSVC, `ENABLE_UNICODE=OFF` | No | 20/28 |
| [curl for Windows](https://curl.se/windows/) 8.24.0_4, x64 MinGW | No | 20/28 |
| System curl 8.23.0 | Yes | 28/28 |

Each build ran seven names as output filenames and working directories, twice. Four output names changed, each on both repetitions. The Action reported eight regressions from ON to OFF and eight fixes in reverse. OFF and the downloaded build had eight matching existing failures. No working-directory case failed.

## Where the characters changed

We passed each synthetic stem twice, once in `--output` and once as literal text preceding `%{filename_effective}` in `--write-out`. We captured raw bytes through a pipe and independently read the directory and file contents. The marker is evidence about argument handling, not a memory trace of curl internals.

| Requested stem | Literal marker with Unicode off | Output on disk | With Unicode on |
| --- | --- | --- | --- |
| `Ā` | `A` | `A.txt` | `Ā.txt` |
| `café` | `cafe` | `cafe.txt` | `café.txt` |
| `你好` | `??` | `__.txt` | `你好.txt` |
| `test_🎬` | `test_??` | `test___.txt` | `test_🎬.txt` |
| `отчёт` | `отчёт` in CP1251 | `отчёт.txt` | `отчёт.txt` |

1. [CMake](https://github.com/curl/curl/blob/curl-8_24_0/CMakeLists.txt#L188-L200) sets the Unicode defines. [The command-line entry point](https://github.com/curl/curl/blob/curl-8_24_0/src/tool_main.c#L143-L154) selects `wmain` or `main`. The narrow argument path loses characters during Windows code-page conversion. Microsoft [documents this exact macron-to-A example](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getcommandlinea#remarks). Every narrow marker matched the default `WideCharToMultiByte` conversion for the local ANSI code page.
2. The normal [output-name handling](https://github.com/curl/curl/blob/curl-8_24_0/src/tool_operate.c#L1119-L1152) passes the name through [glob expansion](https://github.com/curl/curl/blob/curl-8_24_0/src/tool_urlglob.c#L803-L816). The [Windows sanitizer](https://github.com/curl/curl/blob/curl-8_24_0/src/tool_doswin.c#L501-L511) replaces forbidden characters such as `?` with `_`. As a control, the intentionally invalid literal `a?b` produced `a_b.txt` even with Unicode enabled.
3. The resulting path is valid. The transfer succeeds and curl reports success. The name the user intended has already been lost.

A separate `--globoff` control returned write error 23 for `你好` in both narrow builds. It still silently wrote `A.txt` for `Ā.txt`. Sending UTF-8 bytes through `--config -` preserved the marker but produced misdecoded filenames in both narrow builds. Neither option reliably fixes the problem.

We made 64 direct transfers across four builds, eight stems (including the invalid control) and two input methods, plus 12 `--globoff` controls. The direct observations matched between the two narrow builds and between the two Unicode builds. With a different code page the affected names can change. On [the Windows Server runners](https://github.com/deshbylight/PathMatrix/actions/runs/52075682896) with ACP 1252, Cyrillic failed and `café` passed.

## Reproduce the comparison

Use an x64 Visual Studio developer shell with CMake, Ninja, tar and Python 3.11+. Run from a clean PathMatrix checkout. The next commands download and verify the source once.

```powershell
$archive = 'curl-8.24.0.tar.xz'
Invoke-WebRequest "https://curl.se/download/$archive" -OutFile $archive
$sha = 'fc2186817a3966cc99567da5d7284bcd5ed0538d654a634f666ebeeeebe4b174'
if ((Get-FileHash $archive -Algorithm SHA256).Hash -ne $sha) { throw 'Unexpected source digest' }
tar -xf $archive
if ($LASTEXITCODE) { throw 'Source extraction failed' }
foreach ($flag in 'OFF','ON') {
  cmake -S curl-8.24.0 -B "n-$flag" -G Ninja -DCMAKE_BUILD_TYPE=Release `
    -DCURL_USE_SCHANNEL=ON -DCURL_USE_OPENSSL=OFF -DBUILD_SHARED_LIBS=OFF `
    -DBUILD_STATIC_LIBS=ON -DBUILD_TESTING=OFF -DCURL_USE_LIBPSL=OFF -DCURL_ZLIB=OFF `
    -DBUILD_EXAMPLES=OFF -DBUILD_LIBCURL_DOCS=OFF -DBUILD_MISC_DOCS=OFF `
    -DENABLE_CURL_MANUAL=OFF "-DENABLE_UNICODE=$flag"
  if ($LASTEXITCODE) { throw 'Configure failed' }
  cmake --build "n-$flag" --config Release --target curl --parallel 4
  if ($LASTEXITCODE) { throw 'Build failed' }
}
python tools/prepare_curl.py local-curl
python pm.py check local-curl/curl.toml --baseline .\n-ON\src\curl.exe --candidate .\n-OFF\src\curl.exe
$LASTEXITCODE
python benchmarks/windows/curl_unicode.py .\n-OFF\src\curl.exe .\n-ON\src\curl.exe
```

The [independent probe](../benchmarks/windows/curl_unicode.py) accepts additional trusted executables. It prints hex markers and synthetic filenames as JSON. It never uploads files. Its ACP is the probe process's code page. A different application manifest can select another code page.

For a real deployment, look for `Unicode` in `curl.exe -V`, then test the exact executable on the target machine. When building curl yourself, enable `-DENABLE_UNICODE=ON`. The feature flag is a clue. Verify the resulting filename and payload. This limitation has [prior public discussion](https://github.com/curl/curl-for-win/discussions/55). We did not establish a new upstream version regression or recover the exact compiler flags of third-party binaries.
