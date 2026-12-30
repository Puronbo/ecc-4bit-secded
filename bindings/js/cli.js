#!/usr/bin/env node
import { readFileSync, writeFileSync } from 'node:fs';
import {
  encode, decode, encode64, decode64, encode64Raw, decode64Raw,
  decodeWithStats, decode64WithStats, decode64RawWithStats,
  addHeader, readHeader, encodeWithHeader,
} from './ecc.js';

const pkg = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8'));
const REPORT_LIMIT = 16;

const commands = {
  encode: { kind: 'encode', mode: '4' },
  decode: { kind: 'decode', mode: '4' },
  check: { kind: 'check', mode: '4' },
  repair: { kind: 'repair', mode: '4' },
  encode64: { kind: 'encode', mode: '64' },
  decode64: { kind: 'decode', mode: '64' },
  check64: { kind: 'check', mode: '64' },
  repair64: { kind: 'repair', mode: '64' },
  encode64raw: { kind: 'encode', mode: '64raw' },
  decode64raw: { kind: 'decode', mode: '64raw' },
  check64raw: { kind: 'check', mode: '64raw' },
  repair64raw: { kind: 'repair', mode: '64raw' },
};

function usage() {
  return `usage:
  ecc-secded encode <input> [output]
  ecc-secded decode <input> [output]
  ecc-secded check <input>
  ecc-secded repair <input> [output]
  ecc-secded encode64 <input> [output]
  ecc-secded decode64 <input> [output]
  ecc-secded check64 <input>
  ecc-secded repair64 <input> [output]
  ecc-secded encode64raw <input> [output]
  ecc-secded decode64raw <input> [output]
  ecc-secded check64raw <input>
  ecc-secded repair64raw <input> [output]
  ecc-secded --version
  ecc-secded --help

Options:
  --mode <4|64|64raw|auto>  Override the command mode. auto detects the
                            mode for decode, check, and repair commands.
  --raw                     Write raw output without the file header.
  --hash                    Store a CRC-32 of the decoded content in the
                            header (encode and repair commands).
  --json                    Print a JSON summary to stdout. The output
                            must be a file, not stdout.

Use - for stdin or stdout. If input or output is omitted, - is used.
check commands verify data and write no output. repair commands write a
valid encoded copy. 64-bit raw mode has no length word and keeps zero
padding in the last block.
Encode commands add a 6-byte header (ECCF, version 1, mode). Decode,
check, and repair commands read the header and use its mode. Use --raw
on encode to write legacy raw output without a header.`;
}

async function readInput(path) {
  if (path === '-') {
    const chunks = [];
    for await (const chunk of process.stdin) chunks.push(chunk);
    return new Uint8Array(Buffer.concat(chunks));
  }
  try {
    return new Uint8Array(readFileSync(path));
  } catch (err) {
    throw new Error(`cannot read ${path}: ${err.message}`);
  }
}

async function writeOutput(path, bytes) {
  if (path === '-') {
    await new Promise((resolve, reject) => {
      process.stdout.write(Buffer.from(bytes), (err) => (err ? reject(err) : resolve()));
    });
    return;
  }
  try {
    writeFileSync(path, bytes);
  } catch (err) {
    throw new Error(`cannot write ${path}: ${err.message}`);
  }
}

function statsFor(mode, bytes) {
  if (mode === '4') return decodeWithStats(bytes);
  if (mode === '64') return decode64WithStats(bytes);
  return decode64RawWithStats(bytes);
}

function encodeFor(mode, bytes) {
  if (mode === '4') return encode(bytes);
  if (mode === '64') return encode64(bytes);
  return encode64Raw(bytes);
}

function detectMode(bytes) {
  const candidates = [];
  if (bytes.length > 0 && bytes.length % 9 === 0) {
    try {
      decode64WithStats(bytes);
      candidates.push('64');
    } catch (err) { /* not 64-bit */ }
  }
  let rawOk = false;
  let rawPadded = false;
  if (bytes.length > 0 && bytes.length % 9 === 0) {
    try {
      const last = decode64RawWithStats(bytes.slice(bytes.length - 9));
      rawOk = true;
      rawPadded = last.data[7] === 0;
    } catch (err) {
      rawOk = false;
    }
  }
  let fourOk = false;
  if (bytes.length % 2 === 0) {
    try {
      decodeWithStats(bytes);
      fourOk = true;
    } catch (err) {
      fourOk = false;
    }
  }
  if (rawOk && rawPadded) candidates.push('64raw');
  if (fourOk) candidates.push('4');
  if (rawOk && !rawPadded) candidates.push('64raw');
  if (candidates.length === 0) throw new Error('cannot detect mode');
  return { mode: candidates[0], candidates };
}

function formatPositions(mode, corrections, payloadBlocks) {
  const shown = corrections.slice(0, REPORT_LIMIT).map((item) => {
    if (mode === '4') {
      const byte = Math.floor(item.codeword / 2);
      const half = item.codeword % 2 === 0 ? 'low' : 'high';
      return `byte ${byte} ${half} position ${item.bit}`;
    }
    if (item.codeword < payloadBlocks) {
      return `block ${item.codeword} position ${item.bit}`;
    }
    return `length word position ${item.bit}`;
  });
  if (corrections.length > REPORT_LIMIT) {
    shown.push(`and ${corrections.length - REPORT_LIMIT} more`);
  }
  return shown.length ? ` (${shown.join(', ')})` : '';
}

function printSummary(label, stats, corrections, mode, payloadBlocks) {
  const bits = `${stats.correctedBits} corrected bit${stats.correctedBits === 1 ? '' : 's'}`;
  const positions = formatPositions(mode, corrections, payloadBlocks);
  process.stderr.write(`${label}: ${stats.bytes} bytes, ${bits}${positions}\n`);
}

function payloadBlocksFor(mode, inputLength) {
  if (mode === '64') return inputLength / 9 - 1;
  if (mode === '64raw') return inputLength / 9;
  return 0;
}

async function main() {
  const rawArgs = process.argv.slice(2);
  let json = false;
  let raw = false;
  let hash = false;
  let modeOverride = null;
  const args = [];
  for (let i = 0; i < rawArgs.length; i++) {
    const arg = rawArgs[i];
    if (arg === '--json') {
      json = true;
    } else if (arg === '--raw') {
      raw = true;
    } else if (arg === '--hash') {
      hash = true;
    } else if (arg === '--mode') {
      modeOverride = rawArgs[++i];
      if (!modeOverride) throw new Error('--mode needs a value');
    } else if (arg.startsWith('--mode=')) {
      modeOverride = arg.slice('--mode='.length);
    } else {
      args.push(arg);
    }
  }
  if (modeOverride !== null && !['4', '64', '64raw', 'auto'].includes(modeOverride)) {
    throw new Error(`unknown mode: ${modeOverride}`);
  }

  if (args.length === 0 || args[0] === '-h' || args[0] === '--help') {
    process.stdout.write(`${usage()}\n`);
    return;
  }
  if (args[0] === '-v' || args[0] === '--version') {
    process.stdout.write(`ecc-secded ${pkg.version}\n`);
    return;
  }

  const command = commands[args[0]];
  if (!command) throw new Error(`unknown command: ${args[0]}`);
  const rest = args.slice(1);
  const takesOutput = command.kind !== 'check';
  if (takesOutput ? rest.length > 2 : rest.length > 1) {
    throw new Error(`too many arguments for ${args[0]}`);
  }
  const inputPath = rest[0] || '-';
  const outputPath = rest[1] || '-';
  if (json && takesOutput && outputPath === '-') {
    throw new Error('--json needs an output file, not stdout');
  }
  const input = await readInput(inputPath);

  if (raw && command.kind !== 'encode') {
    throw new Error('--raw works only for encode commands');
  }
  if (hash && command.kind !== 'encode' && command.kind !== 'repair') {
    throw new Error('--hash works only for encode and repair commands');
  }

  let mode = command.mode;
  let detected = false;
  let hasHeader = false;
  let payload = input;
  if (command.kind === 'encode') {
    if (modeOverride === 'auto') throw new Error('--mode auto works only for decode, check, and repair');
    if (modeOverride !== null) mode = modeOverride;
  } else {
    const header = readHeader(input);
    if (header !== null) {
      mode = header.mode;
      payload = header.data;
      detected = true;
      hasHeader = true;
    } else if (modeOverride === 'auto') {
      mode = detectMode(input).mode;
      detected = true;
    } else if (modeOverride !== null) {
      mode = modeOverride;
    }
  }

  if (command.kind === 'encode') {
    const payloadOut = encodeFor(mode, input);
    let encoded;
    if (raw) {
      encoded = payloadOut;
    } else if (hash) {
      encoded = encodeWithHeader(mode, input);
    } else {
      encoded = addHeader(mode, payloadOut);
    }
    await writeOutput(outputPath, encoded);
    if (json) {
      process.stdout.write(`${JSON.stringify({
        command: args[0], mode, header: !raw, bytes: encoded.length, correctedBits: 0,
        corrections: [], payloadBlocks: 0, output: outputPath,
      })}\n`);
    }
    return;
  }

  if (command.kind === 'repair') {
    const result = statsFor(mode, payload);
    const payloadBlocks = payloadBlocksFor(mode, payload.length);
    const repairedPayload = encodeFor(mode, result.data);
    const repaired = hasHeader
      ? (hash ? encodeWithHeader(mode, result.data) : addHeader(mode, repairedPayload))
      : repairedPayload;
    await writeOutput(outputPath, repaired);
    if (json) {
      process.stdout.write(`${JSON.stringify({
        command: args[0], mode, detected, header: hasHeader, bytes: repaired.length,
        correctedBits: result.stats.correctedBits,
        corrections: result.corrections, payloadBlocks, output: outputPath,
      })}\n`);
    } else {
      if (detected) process.stderr.write(`detected mode: ${mode}\n`);
      printSummary('repair', { ...result.stats, bytes: repaired.length },
        result.corrections, mode, payloadBlocks);
    }
    return;
  }

  const result = statsFor(mode, payload);
  const payloadBlocks = payloadBlocksFor(mode, payload.length);
  const label = args[0];
  if (command.kind === 'decode') {
    await writeOutput(outputPath, result.data);
  }
  if (json) {
    const summary = {
      command: label, mode, detected, header: hasHeader, bytes: result.stats.bytes,
      correctedBits: result.stats.correctedBits,
      corrections: result.corrections, payloadBlocks,
    };
    if (command.kind === 'decode') summary.output = outputPath;
    process.stdout.write(`${JSON.stringify(summary)}\n`);
  } else {
    if (detected) process.stderr.write(`detected mode: ${mode}\n`);
    printSummary(label, result.stats, result.corrections, mode, payloadBlocks);
  }
}

main().catch((err) => {
  process.stderr.write(`ecc-secded: ${err.message}\n`);
  process.exitCode = 1;
});
