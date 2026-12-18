import {
  encode, decode, encode64, decode64, encode64Raw, decode64Raw,
  decodeWithStats, decode64WithStats, decode64RawWithStats,
} from './ecc.js';

export const MODES = ['4', '64', '64raw'];

export function normalizeMode(mode) {
  if (!MODES.includes(mode)) throw new Error('unknown mode');
  return mode;
}

export function modeLabel(mode) {
  if (mode === '64') return '64-bit';
  if (mode === '64raw') return '64-bit raw';
  return '4-bit';
}

export function encodeMode(mode, bytes) {
  if (mode === '64') return encode64(bytes);
  if (mode === '64raw') return encode64Raw(bytes);
  return encode(bytes);
}

export function decodeMode(mode, bytes) {
  if (mode === '64') {
    const result = decode64WithStats(bytes);
    return { ...result, payloadBlocks: bytes.length / 9 - 1 };
  }
  if (mode === '64raw') {
    const result = decode64RawWithStats(bytes);
    return { ...result, payloadBlocks: bytes.length / 9 };
  }
  return { ...decodeWithStats(bytes), payloadBlocks: 0 };
}

export function runJob({ mode, action, bytes }) {
  const m = normalizeMode(mode);
  const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  if (action === 'encode') {
    const data = encodeMode(m, input);
    return {
      mode: m,
      action,
      data,
      stats: { bytes: data.length, correctedBits: 0, uncorrectable: 0 },
      corrections: [],
      payloadBlocks: 0,
    };
  }
  if (action === 'decode') {
    const result = decodeMode(m, input);
    return { mode: m, action, ...result };
  }
  throw new Error('unknown action');
}

export function formatCorrections(mode, corrections, payloadBlocks, limit = 8) {
  if (!corrections || corrections.length === 0) return '';
  const shown = corrections.slice(0, limit).map((item) => {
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
  if (corrections.length > limit) {
    shown.push(`and ${corrections.length - limit} more`);
  }
  return ` (${shown.join(', ')})`;
}

export function correctionSummary(mode, result) {
  const bits = `${result.stats.correctedBits} corrected bit${result.stats.correctedBits === 1 ? '' : 's'}`;
  return `${bits}${formatCorrections(mode, result.corrections, result.payloadBlocks)}`;
}
