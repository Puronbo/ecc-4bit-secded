import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const cli = new URL('./cli.js', import.meta.url).pathname;
const dir = mkdtempSync(join(tmpdir(), 'ecc-cli-'));

function run(args, input, binary = false) {
  return spawnSync(process.execPath, [cli, ...args], {
    input,
    encoding: binary ? undefined : 'utf8',
  });
}

function fail(message) {
  console.error('CLI FAIL:', message);
  rmSync(dir, { recursive: true, force: true });
  process.exit(1);
}

function expect(condition, message) {
  if (!condition) fail(message);
}

try {
  const version = run(['--version']);
  expect(version.status === 0 && version.stdout.trim() === 'ecc-secded 1.5.0', 'version');
  const help = run(['--help']);
  expect(help.status === 0 && help.stdout.includes('encode64raw'), 'help');
  expect(run(['bogus']).status === 1, 'unknown command fails');

  const text = 'hello';
  for (const command of ['encode', 'encode64', 'encode64raw']) {
    const encoded = run([command], text, true);
    expect(encoded.status === 0 && encoded.stdout.length > 0, `${command} stdin/stdout`);
  }

  const enc4 = run(['encode'], text, true);
  const dec4 = run(['decode'], enc4.stdout, true);
  expect(dec4.status === 0 && dec4.stdout.toString() === text, '4-bit round trip');
  expect(dec4.stderr.includes('5 bytes, 0 corrected bits'), '4-bit summary');

  const enc64 = run(['encode64'], text, true);
  const dec64 = run(['decode64'], enc64.stdout, true);
  expect(dec64.status === 0 && dec64.stdout.toString() === text, '64-bit round trip');
  expect(dec64.stderr.includes('5 bytes, 0 corrected bits'), '64-bit summary');

  const encRaw = run(['encode64raw'], text, true);
  const decRaw = run(['decode64raw'], encRaw.stdout, true);
  expect(decRaw.status === 0 && decRaw.stdout.equals(Buffer.from(`${text}\0\0\0`)),
    'raw round trip keeps padding');
  expect(decRaw.stderr.includes('8 bytes, 0 corrected bits'), 'raw summary');

  const inputPath = join(dir, 'input.bin');
  const encodedPath = join(dir, 'encoded.bin');
  const decodedPath = join(dir, 'decoded.bin');
  writeFileSync(inputPath, 'file test');
  expect(run(['encode', inputPath, encodedPath]).status === 0, 'file encode');
  const fileDecode = run(['decode', encodedPath, decodedPath]);
  expect(fileDecode.status === 0 && readFileSync(decodedPath, 'utf8') === 'file test', 'file decode');

  const check = run(['check', encodedPath]);
  expect(check.status === 0 && check.stdout === '', 'check writes no output');
  expect(check.stderr.includes('9 bytes, 0 corrected bits'), 'check summary');

  // Single-bit correction in 4-bit mode: byte 0x05 -> codewords 2d 00; flip bit 3.
  const broken4 = join(dir, 'broken4.bin');
  const repaired4 = join(dir, 'repaired4.bin');
  writeFileSync(broken4, Uint8Array.from([0x25, 0x00]));
  const fixed4 = run(['repair', broken4, repaired4]);
  expect(fixed4.status === 0, '4-bit repair exits 0');
  expect(readFileSync(repaired4).equals(Buffer.from([0x2d, 0x00])), '4-bit repair output');
  expect(fixed4.stderr.includes('1 corrected bit (byte 0 low position 4)'), '4-bit repair summary');
  const decoded4 = run(['decode', broken4], undefined, true);
  expect(decoded4.status === 0 && decoded4.stdout.equals(Buffer.from([0x05])), '4-bit single-bit correction');
  expect(decoded4.stderr.includes('1 corrected bit (byte 0 low position 4)'), '4-bit decode correction summary');

  // Double-bit error fails and must not create the output file.
  const brokenDouble = join(dir, 'double4.bin');
  const failedOutput = join(dir, 'should-not-exist.bin');
  writeFileSync(brokenDouble, Uint8Array.from([0x35, 0x00]));
  const failed = run(['decode', brokenDouble, failedOutput]);
  expect(failed.status === 1, 'double-bit decode exits 1');
  expect(!existsSync(failedOutput), 'double-bit decode writes no output');
  expect(failed.stderr.includes('uncorrectable'), 'double-bit error message');

  // 64-bit correction summary from the "hello" vector.
  const hello64 = Buffer.from('c2568c0ddb1b0000802d0000000000000000', 'hex');
  hello64[0] ^= 0x10;
  const decoded64 = run(['decode64'], hello64, true);
  expect(decoded64.status === 0 && decoded64.stdout.toString() === 'hello', '64-bit correction');
  expect(decoded64.stderr.includes('1 corrected bit (block 0 position 5)'), '64-bit correction summary');

  const broken64 = join(dir, 'broken64.bin');
  const repaired64 = join(dir, 'repaired64.bin');
  writeFileSync(broken64, hello64);
  const fixed64 = run(['repair64', broken64, repaired64]);
  expect(fixed64.status === 0, '64-bit repair exits 0');
  expect(readFileSync(repaired64).equals(Buffer.from('c2568c0ddb1b0000802d0000000000000000', 'hex')),
    '64-bit repair output');
  expect(fixed64.stderr.includes('1 corrected bit (block 0 position 5)'), '64-bit repair summary');

  // Raw repair fixes a single-bit error in the first block.
  const raw = Buffer.from('c2568c0ddb1b000080', 'hex');
  const rawBroken = Buffer.from(raw);
  rawBroken[0] ^= 0x10;
  const fixedRaw = run(['repair64raw'], rawBroken, true);
  expect(fixedRaw.status === 0 && fixedRaw.stdout.length === 9, 'raw repair output length');
  expect(fixedRaw.stdout.equals(raw), 'raw repair output');
  expect(fixedRaw.stderr.includes('9 bytes, 1 corrected bit (block 0 position 5)'), 'raw repair summary');

  // Malformed inputs fail cleanly.
  const odd4 = run(['decode'], Buffer.from([0]));
  expect(odd4.status === 1 && odd4.stderr.includes('bad length'), 'odd 4-bit length rejected');
  const short64 = run(['decode64'], Buffer.from([0]));
  expect(short64.status === 1 && short64.stderr.includes('bad length'), 'bad 64-bit length rejected');
  const shortRaw = run(['decode64raw'], Buffer.from([0]));
  expect(shortRaw.status === 1 && shortRaw.stderr.includes('bad length'), 'bad raw length rejected');
  const double64 = Buffer.from('c2568c0ddb1b0000802d0000000000000000', 'hex');
  double64[0] ^= 0x10;
  double64[0] ^= 0x01;
  const bad64 = run(['decode64'], double64);
  expect(bad64.status === 1 && bad64.stderr.includes('uncorrectable'), '64-bit double rejected');

  // JSON output and mode auto-detect.
  const jsonOut = join(dir, 'json-out.bin');
  const jsonEnc = run(['encode64', '--json', inputPath, jsonOut]);
  expect(jsonEnc.status === 0, 'json encode exits 0');
  const encSummary = JSON.parse(jsonEnc.stdout);
  expect(encSummary.mode === '64' && encSummary.bytes > 0 && encSummary.output === jsonOut,
    'json encode summary');
  const jsonDecPath = join(dir, 'json-dec.bin');
  const jsonDec = run(['decode', '--json', '--mode', 'auto', jsonOut, jsonDecPath]);
  expect(jsonDec.status === 0, 'json auto decode exits 0');
  const decSummary = JSON.parse(jsonDec.stdout);
  expect(decSummary.mode === '64' && decSummary.detected === true, 'json auto decode mode');
  expect(decSummary.bytes === 9 && decSummary.correctedBits === 0, 'json auto decode stats');
  expect(readFileSync(jsonDecPath, 'utf8') === 'file test', 'json auto decode data');
  const auto4 = run(['decode', '--mode=auto'], enc4.stdout, true);
  expect(auto4.status === 0 && auto4.stdout.toString() === text, 'auto 4-bit decode');
  expect(auto4.stderr.includes('detected mode: 4'), 'auto 4-bit message');
  const autoRaw = run(['decode', '--mode', 'auto'], encRaw.stdout, true);
  expect(autoRaw.status === 0 && autoRaw.stdout.equals(Buffer.from(`${text}\0\0\0`)),
    'auto raw decode');
  const jsonStdout = run(['decode', '--json'], enc4.stdout, true);
  expect(jsonStdout.status === 1 && jsonStdout.stderr.includes('output file'),
    'json rejects stdout output');
  const badMode = run(['decode', '--mode', 'bad'], enc4.stdout, true);
  expect(badMode.status === 1 && badMode.stderr.includes('unknown mode'), 'bad mode rejected');

  // Encode adds a header by default; --raw writes the legacy raw format.
  expect(enc4.stdout.subarray(0, 4).toString() === 'ECCF', 'encode header magic');
  expect(enc4.stdout.length === text.length * 2 + 10, 'encode header length');
  const rawEnc4 = run(['encode', '--raw'], text, true);
  expect(rawEnc4.status === 0 && rawEnc4.stdout.length === text.length * 2, 'raw encode length');
  expect(rawEnc4.stdout.subarray(0, 4).toString() !== 'ECCF', 'raw encode has no header');
  expect(run(['decode', '--raw'], enc4.stdout, true).status === 1, 'raw rejected on decode');
  // A header overrides a wrong selected mode and command mode.
  const wrongMode = run(['decode64'], enc4.stdout, true);
  expect(wrongMode.status === 0 && wrongMode.stdout.toString() === text, 'header overrides command mode');
  expect(wrongMode.stderr.includes('detected mode: 4'), 'header detected message');
  const headerRepair = run(['repair'], enc4.stdout, true);
  expect(headerRepair.status === 0 && headerRepair.stdout.equals(enc4.stdout), 'repair keeps header');
  const brokenHeader = Buffer.from(enc4.stdout);
  brokenHeader[10] ^= 0x08;
  const headerDecode = run(['decode'], brokenHeader, true);
  expect(headerDecode.status === 0 && headerDecode.stdout.toString() === text, 'header decode correction');
  expect(headerDecode.stderr.includes('1 corrected bit (byte 0 low position 4)'), 'header decode positions exclude header');
  const badVersion = Buffer.from(enc4.stdout);
  badVersion[4] = 3;
  const badHeader = run(['decode'], badVersion, true);
  expect(badHeader.status === 1 && badHeader.stderr.includes('bad header version'), 'bad header version rejected');
  const badHeaderMode = Buffer.from(enc4.stdout);
  badHeaderMode[5] = 0x39;
  const badModeHeader = run(['decode'], badHeaderMode, true);
  expect(badModeHeader.status === 1 && badModeHeader.stderr.includes('bad header mode'), 'bad header mode rejected');

  console.log('PASS: CLI');
} finally {
  rmSync(dir, { recursive: true, force: true });
}
