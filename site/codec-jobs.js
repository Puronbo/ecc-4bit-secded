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

function bytesToBigInt(bytes) {
  let value = 0n;
  for (let i = 7; i >= 0; i--) value = (value << 8n) | BigInt(bytes[i]);
  return value;
}

function bigIntToBytes(value) {
  const out = new Uint8Array(8);
  let rest = value;
  for (let i = 0; i < 8; i++) {
    out[i] = Number(rest & 0xffn);
    rest >>= 8n;
  }
  return out;
}

// Guess the mode of an encoded buffer. 64-bit files have a length word, so
// they are detected with high confidence. 4-bit and raw 64-bit data can both
// have an even length, so raw data is preferred only when its last block has
// zero padding. The result lists every mode that decodes without error.
export function detectMode(bytes) {
  const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const candidates = [];
  if (input.length > 0 && input.length % 9 === 0) {
    try {
      decode64WithStats(input);
      candidates.push('64');
    } catch (err) {
      // Not 64-bit with a length word.
    }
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

function concat(a, b) {
  if (a.length === 0) return b;
  if (b.length === 0) return a;
  const out = new Uint8Array(a.length + b.length);
  out.set(a);
  out.set(b, a.length);
  return out;
}

function createEncodeStream(mode) {
  let carry = new Uint8Array(0);
  let totalIn = 0;
  let totalOut = 0;

  return {
    push(bytes) {
      const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
      totalIn += input.length;
      if (mode === '4') {
        const data = encode(input);
        totalOut += data.length;
        return { data, corrections: [] };
      }
      const merged = concat(carry, input);
      const blocks = Math.floor(merged.length / 8);
      let data = new Uint8Array(0);
      if (blocks > 0) {
        data = encode64Raw(merged.subarray(0, blocks * 8));
        totalOut += data.length;
      }
      carry = merged.slice(blocks * 8);
      return { data, corrections: [] };
    },
    finish() {
      const parts = [];
      if (mode !== '4' && carry.length > 0) {
        const padded = new Uint8Array(8);
        padded.set(carry);
        parts.push(encode64Raw(padded));
        carry = new Uint8Array(0);
      }
      if (mode === '64') {
        parts.push(encode64Raw(bigIntToBytes(BigInt(totalIn))));
      }
      const data = concat(parts[0] || new Uint8Array(0),
        parts.length > 1 ? parts[1] : new Uint8Array(0));
      totalOut += data.length;
      return { data, corrections: [] };
    },
    summary() {
      return {
        mode,
        action: 'encode',
        stats: { bytes: totalOut, correctedBits: 0, uncorrectable: 0 },
        corrections: [],
        payloadBlocks: 0,
      };
    },
  };
}

function createDecodeStream(mode) {
  let carry = new Uint8Array(0);
  let held = null;
  let pending = null;
  let payloadBlocks = 0;
  let outBytes = 0;
  let correctedBits = 0;
  const corrections = [];

  function addCorrections(list, offset) {
    const added = [];
    for (const item of list) {
      const entry = { codeword: item.codeword + offset, bit: item.bit };
      corrections.push(entry);
      added.push(entry);
    }
    correctedBits += list.length;
    return added;
  }

  return {
    push(bytes) {
      const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
      if (mode === '4') {
        const merged = concat(carry, input);
        const usable = merged.length - (merged.length % 2);
        carry = merged.slice(usable);
        if (usable === 0) return { data: new Uint8Array(0), corrections: [] };
        const result = decodeWithStats(merged.subarray(0, usable));
        const added = addCorrections(result.corrections, outBytes);
        outBytes += result.stats.bytes;
        return { data: result.data, corrections: added };
      }

      const merged = concat(carry, input);
      const blocks = Math.floor(merged.length / 9);
      const parts = [];
      const added = [];
      for (let i = 0; i < blocks; i++) {
        const block = merged.slice(i * 9, i * 9 + 9);
        if (mode === '64') {
          if (held === null) {
            held = block;
            continue;
          }
          const result = decode64RawWithStats(held);
          added.push(...addCorrections(result.corrections, payloadBlocks));
          if (pending !== null) {
            parts.push(pending);
            outBytes += 8;
          }
          pending = result.data;
          payloadBlocks++;
          held = block;
        } else {
          const result = decode64RawWithStats(block);
          added.push(...addCorrections(result.corrections, payloadBlocks));
          parts.push(result.data);
          outBytes += 8;
          payloadBlocks++;
        }
      }
      carry = merged.slice(blocks * 9);
      let data = new Uint8Array(0);
      if (parts.length > 0) {
        data = new Uint8Array(parts.length * 8);
        for (let i = 0; i < parts.length; i++) data.set(parts[i], i * 8);
      }
      return { data, corrections: added };
    },
    finish() {
      if (mode === '4') {
        if (carry.length !== 0) throw new Error('bad length');
        return { data: new Uint8Array(0), corrections: [] };
      }
      if (carry.length !== 0) throw new Error('bad length');
      if (mode === '64raw') {
        return { data: new Uint8Array(0), corrections: [] };
      }
      if (held === null) throw new Error('bad length');
      const lengthResult = decode64RawWithStats(held);
      const added = addCorrections(lengthResult.corrections, payloadBlocks);
      const length = bytesToBigInt(lengthResult.data);
      if (payloadBlocks === 0) {
        if (length !== 0n) throw new Error('bad length');
      } else if (length > BigInt(payloadBlocks * 8) ||
                 length <= BigInt((payloadBlocks - 1) * 8)) {
        throw new Error('bad length');
      }
      let data = new Uint8Array(0);
      if (payloadBlocks > 0 && pending !== null) {
        const tail = Number(length) - (payloadBlocks - 1) * 8;
        data = pending.slice(0, tail);
        outBytes += tail;
      }
      return { data, corrections: added };
    },
    summary() {
      return {
        mode,
        action: 'decode',
        stats: { bytes: outBytes, correctedBits, uncorrectable: 0 },
        corrections,
        payloadBlocks: mode === '4' ? 0 : payloadBlocks,
      };
    },
  };
}

export function createStreamJob(mode, action) {
  const m = normalizeMode(mode);
  if (action === 'encode') return createEncodeStream(m);
  if (action === 'decode') return createDecodeStream(m);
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
