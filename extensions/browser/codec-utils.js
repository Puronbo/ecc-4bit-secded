import {
  encode, decode, encode64, decode64, encode64Raw, decode64Raw,
  decodeWithStats, decode64WithStats, decode64RawWithStats,
  addHeader, headerFor, readHeader, HEADER_SIZE,
} from './ecc.js';

export { addHeader, headerFor, readHeader, HEADER_SIZE };

export const MODES = ['4', '64', '64raw'];

export function normalizeMode(mode) {
  return MODES.includes(mode) ? mode : '4';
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
  const header = readHeader(bytes);
  if (header !== null) {
    mode = header.mode;
    bytes = header.data;
  }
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

export function encodeWithHeader(mode, bytes) {
  return addHeader(mode, encodeMode(mode, bytes));
}

export function repairMode(mode, bytes) {
  const header = readHeader(bytes);
  const actualMode = header === null ? mode : header.mode;
  const result = decodeMode(actualMode, bytes);
  const payload = encodeMode(actualMode, result.data);
  return {
    data: header === null ? payload : addHeader(actualMode, payload),
    mode: actualMode,
    header: header !== null,
    stats: result.stats,
    corrections: result.corrections,
    payloadBlocks: result.payloadBlocks,
  };
}

// Guess the mode of an encoded buffer. 64-bit data has a length word.
// Raw 64-bit data is preferred only when its last block has zero padding.
export function detectMode(bytes) {
  const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const header = readHeader(input);
  if (header !== null) return { mode: header.mode, candidates: [header.mode], header: true };
  const candidates = [];
  if (input.length > 0 && input.length % 9 === 0) {
    try {
      decode64WithStats(input);
      candidates.push('64');
    } catch (err) { /* not 64-bit */ }
  }
  let rawOk = false;
  let rawPadded = false;
  if (input.length > 0 && input.length % 9 === 0) {
    try {
      const last = decode64RawWithStats(input.slice(input.length - 9));
      rawOk = true;
      rawPadded = last.data[7] === 0;
    } catch (err) {
      rawOk = false;
    }
  }
  let fourOk = false;
  if (input.length % 2 === 0) {
    try {
      decodeWithStats(input);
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

export function toHex(bytes) {
  return Array.from(bytes).map((x) => x.toString(16).padStart(2, '0')).join(' ');
}

export function fromHex(text) {
  const trimmed = String(text).trim();
  if (!trimmed) return new Uint8Array(0);
  const parts = trimmed.split(/[\s,]+/).filter(Boolean);
  const out = new Uint8Array(parts.length);
  for (let i = 0; i < parts.length; i++) {
    if (!/^[0-9a-fA-F]{1,2}$/.test(parts[i])) {
      throw new Error('invalid hex input');
    }
    out[i] = parseInt(parts[i], 16);
  }
  return out;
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
