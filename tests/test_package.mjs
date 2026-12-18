import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const pkgDir = join(root, 'bindings', 'js');
const dir = mkdtempSync(join(tmpdir(), 'ecc-package-'));

function run(cmd, args, cwd) {
  const res = spawnSync(cmd, args, { cwd, encoding: 'utf8' });
  if (res.status !== 0) {
    throw new Error(`${cmd} ${args.join(' ')} failed:\n${res.stdout}\n${res.stderr}`);
  }
  return res;
}

try {
  const pack = run('npm', ['pack', '--json', '--pack-destination', dir], pkgDir);
  const info = JSON.parse(pack.stdout)[0];
  const files = info.files.map((f) => f.path).sort();
  for (const name of ['ecc.js', 'ecc.cjs', 'ecc.d.ts', 'cli.js', 'README.md', 'LICENSE', 'package.json']) {
    assert.ok(files.includes(name), `missing packed file: ${name}`);
  }
  assert.ok(!files.some((f) => f.endsWith('.test.js') || f.endsWith('.test.ts')), 'tests not packed');

  const tarball = join(dir, info.filename);
  const appDir = join(dir, 'app');
  mkdirSync(appDir);
  writeFileSync(join(appDir, 'package.json'), JSON.stringify({ name: 'ecc-package-test', private: true, type: 'module' }));
  run('npm', ['install', '--no-audit', '--no-fund', tarball], appDir);

  writeFileSync(join(appDir, 'check.mjs'), `
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { encode, decode, encode64, decode64, decodeWithStats } from 'ecc-secded';
const input = new Uint8Array([0x68, 0x65, 0x6c, 0x6c, 0x6f]);
assert.deepEqual(Array.from(decode(encode(input))), Array.from(input));
assert.deepEqual(Array.from(decode64(encode64(input))), Array.from(input));
const stats = decodeWithStats(encode(input));
assert.equal(stats.stats.bytes, input.length);
const require = createRequire(import.meta.url);
const cjs = require('ecc-secded');
assert.deepEqual(Array.from(cjs.decode(cjs.encode(input))), Array.from(input));
console.log('import and require OK');
`);
  const check = run(process.execPath, ['check.mjs'], appDir);
  assert.match(check.stdout, /import and require OK/);

  const cli = join(appDir, 'node_modules', '.bin', process.platform === 'win32' ? 'ecc-secded.cmd' : 'ecc-secded');
  const version = run(cli, ['--version'], appDir);
  assert.match(version.stdout, /^ecc-secded \d+\.\d+\.\d+/);
  const encoded = spawnSync(cli, ['encode64'], { cwd: appDir, input: 'hello' });
  assert.equal(encoded.status, 0);
  const decoded = spawnSync(cli, ['decode64', '--mode', 'auto'], { cwd: appDir, input: encoded.stdout });
  assert.equal(decoded.status, 0);
  assert.equal(decoded.stdout.toString(), 'hello');

  console.log('PASS: packed npm package install, import, require, and CLI');
} finally {
  rmSync(dir, { recursive: true, force: true });
}
