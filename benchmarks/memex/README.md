# Windows tar through memex 0.1.1

Used Node 24.19.0 and upstream [roundtrip.js](https://github.com/sainzs/ssainzs-tools/blob/b8c42e92d6772aac5e594bc0f5f0f0ca4a7917c3/packages/memex/lib/roundtrip.js). The package has no runtime dependencies. Obtain [this source revision](https://github.com/sainzs/ssainzs-tools/tree/b8c42e92d6772aac5e594bc0f5f0f0ca4a7917c3/packages/memex) and extract it to a trusted path. From the PathMatrix source directory, pass the path to the upstream package.

```powershell
node benchmarks/memex/trial.mjs .\vendor\ssainzs-tools\packages\memex --smoke
node benchmarks/memex/trial.mjs .\vendor\ssainzs-tools\packages\memex
```

Use a dedicated temporary directory. The upstream roundtrip function retains its seeded directories. The adapter uses the four `legacy-mojibake` fixtures to reduce unrelated variation, with a new nested test directory and sample per command. The wrapper invokes Windows system tar with an argument array. memex calls its child through a shell, so the script path should be plain. Each invocation also includes three controls outside the matrix.

The [report](windows-x64.json) records 28 runs, each flagged as a tree change by `mangled()`. Creating a folder and input already changes the seeded tree. The wrapper selected the archive entry among the `appeared` events. After that step all filenames and exit codes agreed with PathMatrix. A deliberate rename of an existing fixture yielded `missing` and `appeared`. Writing an invalid archive instead of a valid one under the same name produced identical tree events. The memex result covers path changes. It does not interpret the contents of these new archives.

The timed matrix took 2.531 s and the full process took 2.849 s. These values include child-process overhead. The selected fixtures and wrapper do not measure memex performance on its full corpus.
