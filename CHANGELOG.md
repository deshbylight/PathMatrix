# Changelog

## 0.2.0

- Add a [GitHub Action](docs/action.md) for live checks and offline comparisons, including status, counts, job summaries and optional local JSON.
- Reproduce [Windows curl filename conversion](docs/curl-windows.md) by rebuilding the same version with Unicode enabled and disabled.

- Run one scenario against two executables with `check`. Compare individual outcomes, record SHA-256 digests and optional version numbers, and save a path-free JSON diff.
- Use `compare --fail-on regression` for compatible saved v1 reports. The default still signals changes in either direction. Both commands support `--json`.
- Run the [Windows regression workflow](docs/regressions.md) on two Windows images. Check two CPython versions by default or select a curl comparison manually.

## 0.1.0rc1

- Run `diagnose tar` or `diagnose ffmpeg` on a second Windows computer. Each diagnostic uses the fixed built-in cases twice and writes a new local report.
- Check diagnostic reports offline with `review`. The format restricts fields, numeric version strings, case IDs and filenames. Ordinary v1 exports remain available to `compare`.
- Show device-independent environment details and the actual names that changed when comparing two diagnostics. Preserve the existing exit codes for detection and comparison.
- Add a standalone Python zipapp, an optional portable Windows x64 build, a source distribution and instructions for independent reports.

## 0.1.0a2

- Compare v1 reports offline with `pathmatrix compare BEFORE.json AFTER.json`. Detect changed outcomes even when total failures are unchanged. Metadata differences are reported separately.
- Record Python bitness, the configured system ACP and the Python process ACP. Preserve Unicode names in redirected command output.
- Standardize the diagnostic for VMAF JSON nesting beyond 64 levels across Python versions.
- Include a [controlled Windows experiment](benchmarks/windows/README.md), data from x86 and x64, and [reproducible competitor comparisons](benchmarks/COMPARISON-RU.md).
- Add a manually triggered Windows tar workflow. It has not been run on hosted infrastructure.

## 0.1.0a1

- Introduce the offline demo, trusted TOML scenarios, replay, FFmpeg and Windows tar presets, content checks and sanitized JSON reports.
- Preserve the original [FFmpeg observation](docs/cases/ffmpeg.md) and [verification record](docs/verification.md).
