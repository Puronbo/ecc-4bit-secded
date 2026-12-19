import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { decodeMode as webDecode, detectMode as webDetect, encodeMode as webEncode, addHeader as webAddHeader } from '../site/codec-jobs.js';
import { decodeMode as extDecode, detectMode as extDetect, encodeMode as extEncode, addHeader as extAddHeader } from '../extensions/browser/codec-utils.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const cCli = join(root, 'ecc');
const jsCli = join(root, 'bindings', 'js', 'cli.js');

if (!existsSync(cCli)) {
  console.error('C CLI not built: run make first');
  process.exit(1);
}

const dir = mkdtempSync(join(tmpdir(), 'ecc-interop-'));
const input = new Uint8Array(1000);
for (let i = 0; i < input.length; i++) input[i] = (i * 53 + 17) & 0xff;
const inputPath = join(dir, 'input.bin');
writeFileSync(inputPath, input);

function runC(args) {
  const res = spawnSync(cCli, args, { encoding: 'buffer' });
  assert.equal(res.status, 0, `C CLI failed: ${args.join(' ')}\n${res.stderr}`);
  return res;
}

function runJs(args, stdin) {
  const res = spawnSync(process.execPath, [jsCli, ...args], { input: stdin });
  assert.equal(res.status, 0, `JS CLI failed: ${args.join(' ')}\n${res.stderr}`);
  return res;
}

function same(a, b) {
  return Buffer.compare(Buffer.from(a), Buffer.from(b)) === 0;
}

const modes = [
  { name: '4', cEncode: 'encode', cDecode: 'decode', cCheck: 'check', cRepair: 'repair', jsEncode: 'encode', jsDecode: 'decode', jsRepair: 'repair' },
  { name: '64', cEncode: 'encode64', cDecode: 'decode64', cCheck: 'check64', cRepair: 'repair64', jsEncode: 'encode64', jsDecode: 'decode64', jsRepair: 'repair64' },
  { name: '64raw', cEncode: 'encode64raw', cDecode: 'decode64raw', cCheck: 'check64raw', cRepair: 'repair64raw', jsEncode: 'encode64raw', jsDecode: 'decode64raw', jsRepair: 'repair64raw' },
];

try {
  for (const m of modes) {
    const cEncodedPath = join(dir, `c-${m.name}.ecc`);
    runC([m.cEncode, inputPath, cEncodedPath]);
    const cEncoded = readFileSync(cEncodedPath);

    // C encode -> JS CLI decode.
    const jsDecoded = runJs([m.jsDecode, cEncodedPath, '-'], cEncoded);
    if (m.name === '64raw') {
      assert.ok(same(jsDecoded.stdout.subarray(0, input.length), input), `JS CLI decodes C ${m.name}`);
    } else {
      assert.ok(same(jsDecoded.stdout, input), `JS CLI decodes C ${m.name}`);
    }

    // JS encode (raw, legacy format) -> C decode.
    const jsEncoded = runJs([m.jsEncode, '--raw'], input).stdout;
    const jsEncodedPath = join(dir, `js-${m.name}.ecc`);
    writeFileSync(jsEncodedPath, jsEncoded);
    const cDecodedPath = join(dir, `c-dec-${m.name}.bin`);
    runC([m.cDecode, jsEncodedPath, cDecodedPath]);
    const cDecoded = readFileSync(cDecodedPath);
    if (m.name === '64raw') {
      assert.ok(same(cDecoded.subarray(0, input.length), input), `C decodes JS CLI ${m.name}`);
    } else {
      assert.ok(same(cDecoded, input), `C decodes JS CLI ${m.name}`);
    }

    // JS CLI header output decodes in the JS CLI, web, and extension.
    const jsHeader = runJs([m.jsEncode], input).stdout;
    const headerDecoded = runJs([m.jsDecode, '--mode', 'auto'], jsHeader).stdout;
    const headerResult = m.name === '64raw' ? headerDecoded.subarray(0, input.length) : headerDecoded;
    assert.ok(same(headerResult, input), `JS CLI decodes its header output ${m.name}`);
    assert.ok(same(webDecode(m.name, new Uint8Array(jsHeader)).data.subarray(0, m.name === '64raw' ? input.length : undefined), input),
      `web decodes JS CLI header output ${m.name}`);
    assert.ok(same(extDecode(m.name, new Uint8Array(jsHeader)).data.subarray(0, m.name === '64raw' ? input.length : undefined), input),
      `extension decodes JS CLI header output ${m.name}`);
    assert.equal(webDetect(new Uint8Array(jsHeader)).mode, m.name, `web detects header ${m.name}`);
    assert.equal(extDetect(new Uint8Array(jsHeader)).mode, m.name, `extension detects header ${m.name}`);


    // Web and extension helpers decode C output.
    const webResult = webDecode(m.name, new Uint8Array(cEncoded));
    const extResult = extDecode(m.name, new Uint8Array(cEncoded));
    if (m.name === '64raw') {
      assert.ok(same(webResult.data.subarray(0, input.length), input), `web decodes C ${m.name}`);
      assert.ok(same(extResult.data.subarray(0, input.length), input), `extension decodes C ${m.name}`);
    } else {
      assert.ok(same(webResult.data, input), `web decodes C ${m.name}`);
      assert.ok(same(extResult.data, input), `extension decodes C ${m.name}`);
    }

    // Web and extension helpers encode data that the C CLI decodes.
    const webEncoded = webEncode(m.name, input);
    const extEncoded = extEncode(m.name, input);
    assert.ok(same(webEncoded, jsEncoded), `web encode matches JS CLI raw ${m.name}`);
    assert.ok(same(extEncoded, jsEncoded), `extension encode matches JS CLI raw ${m.name}`);

    // Header helpers from the web, extension, and JS CLI agree byte for byte.
    const jsHeaderEncoded = runJs([m.jsEncode], input).stdout;
    assert.ok(same(webAddHeader(m.name, webEncode(m.name, input)), jsHeaderEncoded),
      `web header matches JS CLI ${m.name}`);
    assert.ok(same(extAddHeader(m.name, extEncode(m.name, input)), jsHeaderEncoded),
      `extension header matches JS CLI ${m.name}`);

    // C CLI header output matches the JS CLI byte for byte and cross-decodes.
    const cHeaderPath = join(dir, `c-header-${m.name}.ecc`);
    runC([m.cEncode, '--header', inputPath, cHeaderPath]);
    const cHeader = readFileSync(cHeaderPath);
    assert.ok(same(cHeader, jsHeaderEncoded), `C header matches JS CLI ${m.name}`);
    const jsHeaderPath = join(dir, `js-header-${m.name}.ecc`);
    writeFileSync(jsHeaderPath, jsHeaderEncoded);
    const cHeaderOutPath = join(dir, `c-header-out-${m.name}.bin`);
    runC([m.cDecode, jsHeaderPath, cHeaderOutPath]);
    const cHeaderOut = readFileSync(cHeaderOutPath);
    assert.ok(same(m.name === '64raw' ? cHeaderOut.subarray(0, input.length) : cHeaderOut, input),
      `C decodes JS CLI header output ${m.name}`);

    // Mode detection on C output.
    assert.equal(webDetect(new Uint8Array(cEncoded)).mode, m.name, `web detects ${m.name}`);

    // Single-bit repair across tools.
    const broken = Buffer.from(cEncoded);
    broken[0] ^= 0x01;
    const brokenPath = join(dir, `broken-${m.name}.ecc`);
    writeFileSync(brokenPath, broken);
    const repairedPath = join(dir, `repaired-${m.name}.ecc`);
    runC([m.cRepair, brokenPath, repairedPath]);
    assert.ok(same(readFileSync(repairedPath), cEncoded), `C repair restores ${m.name}`);
    const jsRepaired = runJs([m.jsRepair, brokenPath], broken).stdout;
    assert.ok(same(jsRepaired, cEncoded), `JS repair restores ${m.name}`);
  }

  console.log('PASS: cross-tool interop (C CLI, JS CLI, web, extension)');
} finally {
  rmSync(dir, { recursive: true, force: true });
}
