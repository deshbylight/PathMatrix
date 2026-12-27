# Command and report reference

## Commands

| Command | Behavior |
|---|---|
| `pathmatrix diagnose [tar\|ffmpeg] [--report NEW.json]` | Run a fixed Windows diagnostic twice and write a compact local report. Default is tar. |
| `pathmatrix review REPORT.json` | Validate a diagnostic offline and display a summary. Code 0 indicates valid diagnostic fields even when the target failed or was unavailable. Code 2 means invalid input. |
| `pathmatrix demo [--report NEW.json]` | Run the embedded Python self-test. A deliberate failure is a successful detection when it matches the expected outcome. |
| `pathmatrix plan CONFIG [--case ID] [--repeat N]` | Resolve local programs, show argument templates and list cases without launching the commands. |
| `pathmatrix run CONFIG [--case ID] [--repeat N] [--report NEW.json]` | Run all cases or a selected one with the corresponding ASCII control. |
| `pathmatrix replay CONFIG --case ID [--repeat N] [--report NEW.json]` | Select a case from the current configuration. No report is executed. |
| `pathmatrix check CONFIG --baseline OLD.exe --candidate NEW.exe [--case ID] [--repeat N] [--report NEW.json] [--json]` | Run the same matrix twice per build by default. Exit 1 for any new failure, 2 for an unreliable comparison. |
| `pathmatrix compare BEFORE.json AFTER.json [--fail-on change\|regression] [--json]` | Compare matching, nonredacted v1 observations offline. No binaries are launched. |

See [regression checks](regressions.md) for examples, report fields and the CI workflow. `compare --fail-on regression` requires consistent repeats within each input and only signals a change with exit 1 if at least one case went from PASS to FAIL. The following describes the default `--fail-on change` behavior.

`compare` pairs rows by scenario, changed component, stem and repetition. It checks matching expected names and compares the status, reason, exit code, observed name, exact match and content result. Durations are ignored. Metadata changes are reported separately and never used to infer distinct machines. It displays up to 20 changes and counts all differences. Inputs must be regular files up to 8 MiB each. The command returns 0 for unchanged outcomes even when both sets include failures, 1 for changes in either direction and 2 for unreadable, malformed, incompatible, redacted, inconclusive or errored reports. A comparison of the same selected subset is valid if the controls are present. The tool cannot infer cases absent from both reports.

`CONFIG` means `ffmpeg`, `tar` or a local TOML filename. Run `plan` to see available IDs. For a selected ASCII control only that case runs. Repeats range from 1 to 20. The default is 1 for `plan`, `run` and `replay`, and 2 for `check`. Use a new report file in an existing directory.

## Cross-computer diagnostics

`diagnose` runs only the bundled presets. It produces `pathmatrix-tar.json` or `pathmatrix-ffmpeg.json` in the working directory unless a new JSON filename is supplied. Exit codes match `run`. A diagnostic adds `diagnostic_profile` to schema v1. The profiles are `tar-v1` (28 observations) and `ffmpeg-v1` (48). Numeric release numbers omit arbitrary build suffixes. The format includes timings and environment information. The code pages describe Windows and the Python runner. No code page is inferred for the tested binary.

`review` checks the diagnostic fields, fixed matrix, current allowlist of synthetic filename transformations, statuses and total counts. It cannot certify provenance. An unknown actual name appears as `<redacted>` and blocks exact comparison. Missing programs, filters and failed controls remain visible. Review raw data before sending. `compare` continues to accept ordinary v1 reports and reports from earlier releases. Different profile shapes, incomplete results, redactions or unusable controls prevent a reliable comparison.

## TOML v1

The complete [tar preset](../examples/tar.toml) and [FFmpeg preset](../examples/ffmpeg.toml) are editable examples. To exercise your own trusted writer on Windows, start with this minimal scenario. It expects a program called `writer.exe` which accepts a single filename and produces a nonempty file.

```toml
version = 1
values = ["report", "my report", "отчёт"]
timeout = 15

[[scenarios]]
name = "writer"
program = "writer.exe"
args = ["{output}"]
suffix = ".txt"
check = "nonempty"
```

Save the file as `writer.toml` and preview it with `pathmatrix plan writer.toml`. The three values yield six cases. The binary is needed only for a real run.

- `values` contains 1–64 unique, synthetic, printable stems beginning with `report`. Stems are at most 100 characters and must pass Windows filename and filter syntax checks. The output is always a single relative filename. The directory variant changes the last component of the working directory.
- `timeout` defaults to 15 seconds and accepts integers from 1 to 300. It applies per child process. The direct child is stopped on timeout. A test workspace may be retained because descendants can still hold files.
- Each `[[scenarios]]` needs a distinct ASCII identifier, executable, argument list, suffix and check. Use a trusted PATH or an absolute executable path. On Windows the `tar` alias selects the system executable. Launch is by argument list, with no shell.
- Exactly one argument must contain `{output}`. Use the placeholder alone, `--option={output}` or the specific FFmpeg log options shown in the preset. The substitution includes the suffix. Other arguments are passed literally. Only run scenarios you trust.
- Optional `fixture = true` writes a synthetic `sample.txt` before the command. The source must be unchanged after a successful exit. The runner expects one additional file.

| Check | Acceptance |
|---|---|
| `nonempty` | The first byte can be read. |
| `sample` | Exact bytes `PathMatrix sample\n`, with a single LF character at the end. |
| `vmaf` | JSON containing at most 64 nested arrays or objects, with exactly six frames and integer `frameNum` values 0–5 in order. |
| `psnr` | Six log entries numbered 1–6, each with a following field. |
| `tar` | An uncompressed tar containing one ordinary `sample.txt` with the expected bytes and a zero-filled end. No unpacking to disk. |

All full-content checks read at most 1 MiB plus one sentinel byte. Video checks cover record structure, not numerical accuracy. A failing command is reported as `nonzero_exit` without interpreting any partial output.

## Report v1

Examples are available for [FFmpeg](cases/windows-ffmpeg-0.1.0a1.json) and [tar](cases/windows-tar-0.1.0a1.json). The older [baseline](cases/ffmpeg-path-tests.json) is a separate historical format.

| Field | Type and meaning |
|---|---|
| `schema_version`, `pathmatrix_version` | Integer 1 and software version string. |
| `environment` | OS name, OS version, Python version, `python_bits`, configured Windows `system_ansi_code_page` and runner `process_ansi_code_page`. Unavailable ACP values are null. |
| `program_versions` | Scenario identifier to version string, or null when unavailable. |
| `status` | Overall verdict. Precedence is ERROR, INCONCLUSIVE, FAIL, PASS. |
| `summary` | Integer counts for all four row statuses, including repeated runs and skipped cases. |
| `results` | Ordered list of observations. |
| `mode` | Present with value `demo` for the self-test. Its overall verdict checks expected detections, while counts describe the simulated outputs. |

Each row holds the following fields.

| Fields | Meaning |
|---|---|
| `case_id`, `run`, `filter` | Case identifier, one-based repetition, scenario label. |
| `changed`, `value` | `output_filename` or `working_directory` and the synthetic stem. |
| `expected_file`, `actual_file` | Relative names. The observed name is null when no unique regular output was inspected. |
| `exit_code`, `duration_ms` | Child exit code or null, and elapsed milliseconds for the case. |
| `exact_name`, `content_ok` | True only for an exact match, plus a separate Boolean or null for unchecked content. Read these with the reason and exit code. |
| `status`, `reason` | Final verdict and reason such as `wrong_name` or `filter_unavailable`. |
| `observation` | Optional prior reason when a repeat, control or cleanup changes the verdict. |
| `matched`, `expected_reason` | Demo-only fields describing the self-test expectation. |

A failed ASCII control invalidates its group. Remaining variants in that repetition are skipped. Disagreement across repetitions produces `inconsistent_repeats`. Timeouts, missing programs, unavailable filters and ambiguous outputs are inconclusive. An internal workspace or validation error has its own ERROR status.

The JSON export replaces unknown scenario names and nonstandard filenames with aliases or redactions. Use IDs from local `plan` for custom cases. Executable paths, raw stderr, command arguments, file bodies and environment variables are excluded from the report. Inspect any report before sharing. The local console contains more detail.
