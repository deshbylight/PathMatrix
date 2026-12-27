# Local verification of 0.1.0a1

The source and the wheel were tested on the same Windows 10.0.26300 installation, Python 3.12.2, system ANSI code page 1251.

| Check | Result |
|---|---|
| Source unit and subprocess tests | 37 passed |
| Installed wheel tests with isolated Python | 37 passed |
| Offline self-test | 8/8 matched, including three intentional failures |
| [FFmpeg](cases/ffmpeg.md), two repetitions | 48 rows matched the original observation under strict comparison |
| [System tar](cases/tar.md), two repetitions | All 28 observations matched an independent script |
| Installed CLI vs source | All 76 matrix rows matched after removing elapsed times |
| Replay | The Cyrillic VMAF and accented archive cases each ran alongside their passing ASCII control |

The wheel was installed offline from a directory containing spaces and Cyrillic letters into a new environment with the same path characteristics. One timed run took 3.16 seconds from creating a venv without pip to completing the installed CLI demo. The host pip installed the wheel into that environment using `--python`. This timing excludes Python installation, downloading files and reading documentation.

A restricted workspace initially denied the test that creates a hard link. Both complete suites passed in an environment permitting that operation. The interruption test simulates Python's `KeyboardInterrupt`. It checks status 130 and workspace retention.

The [Windows workflow](../.github/workflows/test.yml) is configured for Python 3.11, 3.12 and 3.13. No hosted run, second Windows environment or different code page was verified for this version. No third-party adoption is implied.
