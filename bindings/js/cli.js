#!/usr/bin/env node
import { readFileSync, writeFileSync } from 'node:fs';
import {
  encode, decode, encode64, decode64, encode64Raw, decode64Raw,
  decodeWithStats, decode64WithStats, decode64RawWithStats,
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

Use - for stdin or stdout. If input or output is omitted, - is used.
check commands verify data and write no output. repair commands write a
valid encoded copy. 64-bit raw mode has no length word and keeps zero
padding in the last block.`;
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

async function main() {
  const args = process.argv.slice(2);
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
  const input = await readInput(inputPath);

  if (command.kind === 'encode') {
    const encoded = encodeFor(command.mode, input);
    await writeOutput(outputPath, encoded);
    return;
  }

  if (command.kind === 'repair') {
    const result = statsFor(command.mode, input);
    const payloadBlocks = command.mode === '64' ? input.length / 9 - 1 : input.length / 9;
    const repaired = encodeFor(command.mode, result.data);
    await writeOutput(outputPath, repaired);
    printSummary('repair', { ...result.stats, bytes: repaired.length },
      result.corrections, command.mode, payloadBlocks);
    return;
  }

  const result = statsFor(command.mode, input);
  const payloadBlocks = command.mode === '64' ? input.length / 9 - 1 : input.length / 9;
  const label = args[0];
  if (command.kind === 'decode') {
    await writeOutput(outputPath, result.data);
  }
  printSummary(label, result.stats, result.corrections, command.mode, payloadBlocks);
}

main().catch((err) => {
  process.stderr.write(`ecc-secded: ${err.message}\n`);
  process.exitCode = 1;
});
