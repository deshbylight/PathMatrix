// Windows x64, Node 20+. Supply the local upstream packages/memex directory.
// Use the programmatic API so only the four legacy-mojibake fixtures are seeded.
import { mkdirSync, readdirSync, renameSync, writeFileSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const values = ['report', 'my report', 'café', 'отчёт', '你好', 'test_🎬', 'Ā']
const cases = ['output_filename', 'working_directory'].flatMap(role =>
  values.map(value => ({
    role, value,
    folder: role === 'output_filename' ? 'wd' : value,
    name: (role === 'output_filename' ? value : 'report') + '.tar'
  })))
const [, , source, opt] = process.argv
if (process.platform !== 'win32') throw Error('Windows is required')
if (source === '--child') {
  // Only called by this harness inside a newly seeded directory.
  if (!process.cwd().split(/[\\/]/).at(-1).startsWith('memex-rt-')) throw Error('test folder required')
  if (opt === 'rename') {
    renameSync(readdirSync('.')[0], 'moved.txt')
    process.exit(0)
  }
  const {folder, name} = cases[opt === 'corrupt' ? 0 : Number(opt)]
  mkdirSync(folder)
  writeFileSync(join(folder, 'sample.txt'), 'PathMatrix sample\n', {flag: 'wx'})
  if (opt === 'corrupt') {
    writeFileSync(join(folder, name), 'broken', {flag: 'wx'})
    process.exit(0)
  }
  const p = spawnSync(join(process.env.SystemRoot, 'System32', 'tar.exe'),
    ['-c', '-f', name, 'sample.txt'], {cwd: folder, stdio: 'ignore', timeout: 15000})
  process.exit(p.status ?? 99)
}
const { roundtrip, mangled } = await import(pathToFileURL(resolve(source, 'lib/roundtrip.js')))
const script = fileURLToPath(import.meta.url)
if (/[%"!\r\n]/.test(script)) throw Error('Use a plain path for the benchmark')
async function run(id) {
  // No filenames or user-supplied strings are interpolated as shell arguments.
  return roundtrip('node "' + script + '" --child ' + id, {category: 'legacy-mojibake'})
}
const rows = []
const start = performance.now()
for (const repetition of (opt === '--smoke' ? [1] : [1, 2])) {
  for (const [index, item] of cases.entries()) {
    if (opt === '--smoke' && ![0, 2, 4].includes(index)) continue
    const r = await run(index)
    if (![0, 1].includes(r.exit) || !r.results.some(d => d.after === item.folder + '/sample.txt'))
      throw Error('child failed before the expected operation')
    const names = r.results.filter(x => x.kind === 'appeared' && x.after.endsWith('.tar'))
    if (names.length > 1) throw Error('unexpected extra archive')
    rows.push({run: repetition, changed: item.role, value: item.value, expected_file: item.name,
      actual_file: names[0]?.after.split('/').at(-1) ?? null, exit_code: r.exit,
      flagged: mangled(r), appeared: r.results.filter(d => d.kind === 'appeared').length})
  }
}
const matrix_ms = Math.round(performance.now() - start)
const ok = await run(0)
const broken = await run('corrupt')
const renamed = await run('rename')
console.log(JSON.stringify({version: '0.1.1', node: process.version, matrix_ms,
  seeded: ok.seeded.length,
  same_tree_after_invalid_content: JSON.stringify(ok.results) === JSON.stringify(broken.results),
  seeded_rename: {flagged: mangled(renamed), events: renamed.results.map(x => x.kind)},
  results: rows}, null, 2))
