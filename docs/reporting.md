# Sharing a Windows diagnostic result

Sharing is voluntary. A passing run on a different configuration is useful. The commands below run locally and do not upload results.

## Run and review

After [installing PathMatrix from PyPI](../README.md#try-it-on-windows), run one of these pairs of commands in a new writable directory. Each diagnostic runs its built-in matrix twice with synthetic inputs.

```powershell
python -m pathmatrix diagnose tar
python -m pathmatrix review pathmatrix-tar.json
```

```powershell
python -m pathmatrix diagnose ffmpeg
python -m pathmatrix review pathmatrix-ffmpeg.json
```

The default check is Windows tar. The FFmpeg check needs a trusted FFmpeg installation. With the standalone archive use `python pathmatrix.pyz` in place of `python -m pathmatrix`. From a source checkout use `python pm.py`.

Reports are saved in the current directory. Existing files are preserved. For another run, choose a fresh filename and review that same file.

```powershell
python -m pathmatrix diagnose tar --report second-tar.json
python -m pathmatrix review second-tar.json
python -m pathmatrix compare pathmatrix-tar.json second-tar.json
```

`review` validates the new diagnostic format offline and shows a summary. Earlier reports and ordinary `run` exports are outside its scope. Check every detail you intend to share, even if validation succeeds.

For `compare`, exit code 0 means the observed outcomes agree, including any repeated failures. Code 1 means an outcome changed. Code 2 means the comparison is unreliable. A change in the environment alone does not establish a fix.

## What to share

A short reviewed summary is enough. An attachment is optional. Use the [Windows report form](https://github.com/deshbylight/PathMatrix/issues/new?template=windows-report.yml) for details you are comfortable making public.

- Name the preset, PathMatrix version, Windows build, Python version and bitness, system and process ANSI code pages, and tested tool version when available.
- Give the result counts and a case ID. Mention the ASCII control, child exit code, expected and actual synthetic names, content check and whether both runs agreed.
- For an inconclusive run or error, include the reason code or describe the last step that worked. If no report was created, omit unavailable details.

Leave out raw terminal logs, command paths, screenshots, environment variables, credentials and personal files. Keep sensitive concerns private and read [SECURITY.md](../SECURITY.md).
