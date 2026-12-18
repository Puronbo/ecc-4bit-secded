import {
  encode, decode, encode64, decode64, encode64Raw, decode64Raw,
  decodeWithStats, decode64WithStats, decode64RawWithStats,
  addHeader, headerFor, readHeader, HEADER_SIZE,
} from './ecc.js';
import { initWasm, wasmDecode, wasmEncode, wasmReady } from './wasm-codec.js';

export { initWasm, wasmReady, addHeader, headerFor, readHeader, HEADER_SIZE };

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

// Use the WebAssembly build when it is loaded, and the pure JavaScript code
// otherwise. Decode falls back to JavaScript for corrected input so that the
// exact bit positions and error messages stay available.
export function encodeFast(mode, bytes) {
  const m = normalizeMode(mode);
  if (wasmReady()) {
    try { return wasmEncode(m, bytes); } catch (err) { /* use JS fallback */ }
  }
  return encodeMode(m, bytes);
}

export function decodeFast(mode, bytes) {
  const header = readHeader(bytes);
  if (header !== null) {
    mode = header.mode;
    bytes = header.data;
  }
  const m = normalizeMode(mode);
  if (wasmReady()) {
    try {
      const result = wasmDecode(m, bytes);
      if (result.stats.correctedBits === 0) {
        const payloadBlocks = m === '64' ? bytes.length / 9 - 1 : m === '64raw' ? bytes.length / 9 : 0;
        return {
          data: result.data,
          stats: { bytes: result.data.length, correctedBits: 0, uncorrectable: 0 },
          corrections: [],
          payloadBlocks,
        };
      }
    } catch (err) { /* use JS for exact errors */ }
  }
  return decodeMode(m, bytes);
}

// Decode a chunk of complete raw blocks and return corrections when needed.
function decodeRawChunk(bytes) {
  if (wasmReady()) {
    try {
      const result = wasmDecode('64raw', bytes);
      if (result.stats.correctedBits === 0) {
        return { data: result.data, corrections: [] };
      }
    } catch (err) { /* use JS for exact errors */ }
  }
  const result = decode64RawWithStats(bytes);
  return { data: result.data, corrections: result.corrections };
}

function decode4Chunk(bytes) {
  if (wasmReady()) {
    try {
      const result = wasmDecode('4', bytes);
      if (result.stats.correctedBits === 0) {
        return { data: result.data, corrections: [] };
      }
    } catch (err) { /* use JS for exact errors */ }
  }
  const result = decodeWithStats(bytes);
  return { data: result.data, corrections: result.corrections };
}

export function runJob({ mode, action, bytes, header = false }) {
  const m = normalizeMode(mode);
  const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  if (action === 'encode') {
    const payload = encodeFast(m, input);
    const data = header ? addHeader(m, payload) : payload;
    return {
      mode: m,
      action,
      header: Boolean(header),
      data,
      stats: { bytes: data.length, correctedBits: 0, uncorrectable: 0 },
      corrections: [],
      payloadBlocks: 0,
    };
  }
  if (action === 'decode') {
    const info = readHeader(input);
    const actualMode = info === null ? m : info.mode;
    const result = decodeFast(actualMode, input);
    return { mode: actualMode, action, header: info !== null, ...result };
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
  const header = readHeader(input);
  if (header !== null) return { mode: header.mode, candidates: [header.mode], header: true };
  const candidates = [];
  if (input.length > 0 && input.length % 9 === 0) {
    try {
      decodeFast('64', input);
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
      decodeFast('4', input);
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

function createEncodeStream(mode, withHeader = false) {
  let carry = new Uint8Array(0);
  let totalIn = 0;
  let totalOut = 0;
  const header = withHeader ? addHeader(mode, new Uint8Array(0)) : new Uint8Array(0);
  let headerPending = withHeader;

  function emitHeader(data) {
    if (!headerPending) return data;
    headerPending = false;
    totalOut += header.length;
    return concat(header, data);
  }

  return {
    push(bytes) {
      const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
      totalIn += input.length;
      if (mode === '4') {
        const data = encodeFast('4', input);
        totalOut += data.length;
        return { data: emitHeader(data), corrections: [] };
      }
      const merged = concat(carry, input);
      const blocks = Math.floor(merged.length / 8);
      let data = new Uint8Array(0);
      if (blocks > 0) {
        data = encodeFast('64raw', merged.subarray(0, blocks * 8));
        totalOut += data.length;
      }
      carry = merged.slice(blocks * 8);
      return { data: emitHeader(data), corrections: [] };
    },
    finish() {
      const parts = [];
      if (mode !== '4' && carry.length > 0) {
        const padded = new Uint8Array(8);
        padded.set(carry);
        parts.push(encodeFast('64raw', padded));
        carry = new Uint8Array(0);
      }
      if (mode === '64') {
        parts.push(encodeFast('64raw', bigIntToBytes(BigInt(totalIn))));
      }
      const data = concat(parts[0] || new Uint8Array(0),
        parts.length > 1 ? parts[1] : new Uint8Array(0));
      totalOut += data.length;
      return { data: emitHeader(data), corrections: [] };
    },
    summary() {
      return {
        mode,
        action: 'encode',
        header: withHeader,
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
  let effectiveMode = mode;
  let headerResolved = false;
  let hasHeader = false;
  let headerBuffer = new Uint8Array(0);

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

  function processInput(input) {
    if (input.length === 0) return { data: new Uint8Array(0), corrections: [] };
    if (effectiveMode === '4') {
      const merged = concat(carry, input);
      const usable = merged.length - (merged.length % 2);
      carry = merged.slice(usable);
      if (usable === 0) return { data: new Uint8Array(0), corrections: [] };
      const result = decode4Chunk(merged.subarray(0, usable));
      const added = addCorrections(result.corrections, outBytes * 2);
      outBytes += result.data.length;
      return { data: result.data, corrections: added };
    }
    if (effectiveMode === '64raw') {
      const merged = concat(carry, input);
      const blocks = Math.floor(merged.length / 9);
      carry = merged.slice(blocks * 9);
      if (blocks === 0) return { data: new Uint8Array(0), corrections: [] };
      const result = decodeRawChunk(merged.subarray(0, blocks * 9));
      const added = addCorrections(result.corrections, payloadBlocks);
      payloadBlocks += blocks;
      outBytes += result.data.length;
      return { data: result.data, corrections: added };
    }

    const merged = concat(carry, input);
    const blocks = Math.floor(merged.length / 9);
    carry = merged.slice(blocks * 9);
    const ready = [];
    for (let i = 0; i < blocks; i++) {
      const block = merged.slice(i * 9, i * 9 + 9);
      if (held === null) { held = block; continue; }
      if (pending === null) { pending = held; held = block; continue; }
      ready.push(pending);
      pending = held;
      held = block;
    }
    const added = [];
    let data = new Uint8Array(0);
    if (ready.length > 0) {
      const raw = new Uint8Array(ready.length * 9);
      for (let i = 0; i < ready.length; i++) raw.set(ready[i], i * 9);
      const result = decodeRawChunk(raw);
      added.push(...addCorrections(result.corrections, payloadBlocks));
      payloadBlocks += ready.length;
      outBytes += result.data.length;
      data = result.data;
    }
    return { data, corrections: added };
  }

  return {
    push(bytes) {
      const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
      if (!headerResolved) {
        headerBuffer = concat(headerBuffer, input);
        if (headerBuffer.length < HEADER_SIZE) {
          return { data: new Uint8Array(0), corrections: [] };
        }
        const info = readHeader(headerBuffer);
        headerResolved = true;
        if (info !== null) {
          effectiveMode = info.mode;
          hasHeader = true;
          headerBuffer = headerBuffer.subarray(HEADER_SIZE);
        }
        const rest = headerBuffer;
        headerBuffer = new Uint8Array(0);
        return processInput(rest);
      }
      return processInput(input);
    },
    finish() {
      let finalData = new Uint8Array(0);
      if (!headerResolved) {
        headerResolved = true;
        const info = readHeader(headerBuffer);
        let rest = headerBuffer;
        if (info !== null) {
          effectiveMode = info.mode;
          hasHeader = true;
          rest = headerBuffer.subarray(HEADER_SIZE);
        }
        headerBuffer = new Uint8Array(0);
        finalData = processInput(rest).data;
      }
      if (effectiveMode === '4') {
        if (carry.length !== 0) throw new Error('bad length');
        return { data: finalData, corrections: [] };
      }
      if (carry.length !== 0) throw new Error('bad length');
      if (effectiveMode === '64raw') {
        return { data: finalData, corrections: [] };
      }
      if (held === null) throw new Error('bad length');
      const lengthResult = decodeRawChunk(held);
      const length = bytesToBigInt(lengthResult.data);
      const pendingResult = pending === null ? null : decodeRawChunk(pending);
      const totalBlocks = payloadBlocks + (pending === null ? 0 : 1);
      if (totalBlocks === 0) {
        if (length !== 0n) throw new Error('bad length');
      } else if (length > BigInt(totalBlocks * 8) ||
                 length <= BigInt((totalBlocks - 1) * 8)) {
        throw new Error('bad length');
      }
      const added = [];
      if (pendingResult !== null) {
        added.push(...addCorrections(pendingResult.corrections, payloadBlocks));
        payloadBlocks++;
      }
      added.push(...addCorrections(lengthResult.corrections, payloadBlocks));
      let data = new Uint8Array(0);
      if (totalBlocks > 0 && pendingResult !== null) {
        const tail = Number(length) - (totalBlocks - 1) * 8;
        data = pendingResult.data.slice(0, tail);
        outBytes += tail;
      }
      return { data: concat(finalData, data), corrections: added };
    },
    summary() {
      return {
        mode: effectiveMode,
        action: 'decode',
        header: hasHeader,
        stats: { bytes: outBytes, correctedBits, uncorrectable: 0 },
        corrections,
        payloadBlocks: effectiveMode === '4' ? 0 : payloadBlocks,
      };
    },
  };
}

export function createStreamJob(mode, action, header = false) {
  const m = normalizeMode(mode);
  if (action === 'encode') return createEncodeStream(m, header);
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
