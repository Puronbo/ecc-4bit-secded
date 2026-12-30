const ECC4_ENCODE = (() => {
    const t = new Uint8Array(16);
    for (let d = 0; d < 16; d++) {
        const d1 = d & 1, d2 = (d >> 1) & 1, d3 = (d >> 2) & 1, d4 = (d >> 3) & 1;
        const p1 = d1 ^ d2 ^ d4;
        const p2 = d1 ^ d3 ^ d4;
        const p3 = d2 ^ d3 ^ d4;
        let code = p1 | (p2 << 1) | (d1 << 2) | (p3 << 3) | (d2 << 4) | (d3 << 5) | (d4 << 6);
        let parity = 0;
        for (let i = 0; i < 7; i++) parity ^= (code >> i) & 1;
        code |= parity << 7;
        t[d] = code;
    }
    return t;
})();

function decode4(code) {
    const bits = [];
    for (let i = 0; i < 8; i++) bits.push((code >> i) & 1);
    const p1 = bits[0], p2 = bits[1], d1 = bits[2], p3 = bits[3];
    const d2 = bits[4], d3 = bits[5], d4 = bits[6], p = bits[7];
    const c1 = p1 ^ d1 ^ d2 ^ d4;
    const c2 = p2 ^ d1 ^ d3 ^ d4;
    const c3 = p3 ^ d2 ^ d3 ^ d4;
    const s = c1 | (c2 << 1) | (c3 << 2);
    const odd = bits.reduce((a, b) => a ^ b, 0);
    let pos = 0;
    if (s !== 0 && odd === 0) return null;
    if (s === 0 && odd === 1) pos = 8;
    else if (s !== 0) pos = s;
    let fixed = code;
    if (pos > 0 && pos < 8) fixed ^= (1 << (pos - 1));
    if (pos === 8) fixed ^= (1 << 7);
    const fb = [];
    for (let i = 0; i < 8; i++) fb.push((fixed >> i) & 1);
    const data = fb[2] | (fb[4] << 1) | (fb[5] << 2) | (fb[6] << 3);
    return { data, corrected: pos !== 0, pos };
}

function encode(input) {
    const out = new Uint8Array(input.length * 2);
    for (let i = 0; i < input.length; i++) {
        out[i * 2] = ECC4_ENCODE[input[i] & 0x0f];
        out[i * 2 + 1] = ECC4_ENCODE[(input[i] >> 4) & 0x0f];
    }
    return out;
}

function decode(input) {
    if (input.length % 2 !== 0) throw new Error('bad length');
    const out = new Uint8Array(input.length / 2);
    for (let i = 0; i < out.length; i++) {
        const low = decode4(input[i * 2]);
        const high = decode4(input[i * 2 + 1]);
        if (!low || !high) throw new Error('uncorrectable');
        out[i] = low.data | (high.data << 4);
    }
    return out;
}

function decodeWithStats(input) {
    if (input.length % 2 !== 0) throw new Error('bad length');
    const out = new Uint8Array(input.length / 2);
    const corrections = [];
    for (let i = 0; i < out.length; i++) {
        const low = decode4(input[i * 2]);
        const high = decode4(input[i * 2 + 1]);
        if (!low || !high) throw new Error('uncorrectable');
        if (low.corrected) corrections.push({ codeword: i * 2, bit: low.pos });
        if (high.corrected) corrections.push({ codeword: i * 2 + 1, bit: high.pos });
        out[i] = low.data | (high.data << 4);
    }
    return {
        data: out,
        stats: { bytes: out.length, correctedBits: corrections.length, uncorrectable: 0 },
        corrections,
    };
}

const DATA_POSITIONS = [];
for (let pos = 1; pos <= 71; pos++) {
    if ((pos & (pos - 1)) !== 0) DATA_POSITIONS.push(pos);
}

function encode64Value(value) {
    const bits = new Array(72).fill(0);
    let db = 0;
    for (let pos = 1; pos <= 71; pos++) {
        if ((pos & (pos - 1)) !== 0) {
            bits[pos - 1] = Number((value >> BigInt(db)) & 1n);
            db++;
        }
    }
    for (let k = 0; k < 7; k++) {
        const cp = 1 << k;
        let parity = 0;
        for (let pos = 1; pos <= 71; pos++) {
            if (pos !== cp && (pos & cp) !== 0) parity ^= bits[pos - 1];
        }
        bits[cp - 1] = parity;
    }
    let overall = 0;
    for (let i = 0; i < 71; i++) overall ^= bits[i];
    bits[71] = overall;
    const out = new Uint8Array(9);
    for (let i = 0; i < 72; i++) {
        if (bits[i]) out[i >> 3] |= (1 << (i & 7));
    }
    return out;
}

function decode64ValueInfo(bytes) {
    if (!(bytes instanceof Uint8Array) || bytes.length !== 9) {
        throw new Error('bad length');
    }
    const bits = [];
    for (let i = 0; i < 72; i++) bits.push((bytes[i >> 3] >> (i & 7)) & 1);
    let syndrome = 0;
    for (let pos = 1; pos <= 71; pos++) {
        if (bits[pos - 1]) syndrome ^= pos;
    }
    let odd = 0;
    for (let i = 0; i < 72; i++) odd ^= bits[i];
    if (syndrome !== 0 && (odd === 0 || syndrome > 71)) return null;
    let pos = 0;
    if (syndrome === 0 && odd === 1) {
        pos = 72;
        bits[71] ^= 1;
    } else if (syndrome !== 0) {
        pos = syndrome;
        bits[syndrome - 1] ^= 1;
    }
    let value = 0n;
    let db = 0;
    for (let pos = 1; pos <= 71; pos++) {
        if ((pos & (pos - 1)) !== 0) {
            if (bits[pos - 1]) value |= (1n << BigInt(db));
            db++;
        }
    }
    return { value, corrected: pos !== 0, pos };
}

function decode64Value(bytes) {
    const result = decode64ValueInfo(bytes);
    return result ? result.value : null;
}

function encode64(input) {
    const blocks = Math.ceil(input.length / 8);
    const out = new Uint8Array((blocks + 1) * 9);
    let total = 0;
    for (let b = 0; b < blocks; b++) {
        let value = 0n;
        for (let i = 0; i < 8; i++) {
            const idx = b * 8 + i;
            const byte = idx < input.length ? input[idx] : 0;
            value |= BigInt(byte) << BigInt(i * 8);
        }
        const code = encode64Value(value);
        out.set(code, b * 9);
    }
    // length word
    const lenCode = encode64Value(BigInt(input.length));
    out.set(lenCode, blocks * 9);
    return out;
}

function decode64(input) {
    if (input.length === 0 || input.length % 9 !== 0) throw new Error('bad length');
    const blocks = input.length / 9;
    const codes = [];
    for (let i = 0; i < blocks; i++) codes.push(input.slice(i * 9, i * 9 + 9));
    const held = codes[codes.length - 1];
    const length = decode64Value(held);
    if (length === null) throw new Error('uncorrectable length');
    const payloadBlocks = blocks - 1;
    // validate
    if (payloadBlocks === 0) {
        if (length !== 0n) throw new Error('bad length');
    } else {
        const n = Number(length);
        if (n > payloadBlocks * 8 || n <= (payloadBlocks - 1) * 8) throw new Error('bad length');
    }
    const out = [];
    // decode payload blocks, holding last
    let pending = null;
    for (let i = 0; i < payloadBlocks; i++) {
        const val = decode64Value(codes[i]);
        if (val === null) throw new Error('uncorrectable');
        const bytes = [];
        for (let j = 0; j < 8; j++) bytes.push(Number((val >> BigInt(j * 8)) & 0xffn));
        if (i < payloadBlocks - 1) {
            out.push(...bytes);
        } else {
            pending = bytes;
        }
    }
    if (payloadBlocks > 0) {
        const tail = Number(length) - (payloadBlocks - 1) * 8;
        out.push(...pending.slice(0, tail));
    }
    return new Uint8Array(out);
}

function encode64Raw(input) {
    const blocks = Math.ceil(input.length / 8) || 0;
    if (blocks === 0) return new Uint8Array(0);
    const out = new Uint8Array(blocks * 9);
    for (let b = 0; b < blocks; b++) {
        let value = 0n;
        for (let i = 0; i < 8; i++) {
            const idx = b * 8 + i;
            const byte = idx < input.length ? input[idx] : 0;
            value |= BigInt(byte) << BigInt(i * 8);
        }
        const code = encode64Value(value);
        out.set(code, b * 9);
    }
    return out;
}

function decode64Raw(input) {
    return decode64RawWithStats(input).data;
}

function decode64WithStats(input) {
    if (input.length === 0 || input.length % 9 !== 0) throw new Error('bad length');
    const blocks = input.length / 9;
    const payloadBlocks = blocks - 1;
    const corrections = [];

    const heldInfo = decode64ValueInfo(input.slice(payloadBlocks * 9, blocks * 9));
    if (heldInfo === null) throw new Error('uncorrectable length');
    if (heldInfo.corrected) {
        corrections.push({ codeword: payloadBlocks, bit: heldInfo.pos });
    }
    const length = heldInfo.value;
    if (payloadBlocks === 0) {
        if (length !== 0n) throw new Error('bad length');
    } else if (length > BigInt(payloadBlocks * 8) ||
               length <= BigInt((payloadBlocks - 1) * 8)) {
        throw new Error('bad length');
    }

    const out = new Uint8Array(Number(length));
    for (let i = 0; i < payloadBlocks; i++) {
        const info = decode64ValueInfo(input.slice(i * 9, i * 9 + 9));
        if (info === null) throw new Error('uncorrectable');
        if (info.corrected) corrections.push({ codeword: i, bit: info.pos });
        const offset = i * 8;
        for (let j = 0; j < 8 && offset + j < out.length; j++) {
            out[offset + j] = Number((info.value >> BigInt(j * 8)) & 0xffn);
        }
    }
    return {
        data: out,
        stats: { bytes: out.length, correctedBits: corrections.length, uncorrectable: 0 },
        corrections,
    };
}

function decode64RawWithStats(input) {
    if (input.length % 9 !== 0) throw new Error('bad length');
    const blocks = input.length / 9;
    const out = new Uint8Array(blocks * 8);
    const corrections = [];
    for (let i = 0; i < blocks; i++) {
        const info = decode64ValueInfo(input.slice(i * 9, i * 9 + 9));
        if (info === null) throw new Error('uncorrectable');
        if (info.corrected) corrections.push({ codeword: i, bit: info.pos });
        for (let j = 0; j < 8; j++) {
            out[i * 8 + j] = Number((info.value >> BigInt(j * 8)) & 0xffn);
        }
    }
    return {
        data: out,
        stats: { bytes: out.length, correctedBits: corrections.length, uncorrectable: 0 },
        corrections,
    };
}

function encode64RawLen(input) {
    const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
    const prefix = new Uint8Array(8);
    let v = bytes.length;
    for (let i = 0; i < 8; i++) { prefix[i] = v & 0xff; v = Math.floor(v / 256); }
    const combined = new Uint8Array(8 + bytes.length);
    combined.set(prefix, 0);
    combined.set(bytes, 8);
    return encode64Raw(combined);
}

function decode64RawLen(input) {
    return decode64RawLenWithStats(input).data;
}

function decode64RawLenWithStats(input) {
    const raw = decode64RawWithStats(input);
    const combined = raw.data;
    if (combined.length < 8) throw new Error('bad length');
    let L = 0;
    for (let i = 7; i >= 0; i--) L = L * 256 + combined[i];
    if (L > combined.length - 8) throw new Error('bad length');
    const out = combined.slice(8, 8 + L);
    return { data: out, stats: { bytes: out.length, correctedBits: raw.stats.correctedBits, uncorrectable: 0 }, corrections: raw.corrections };
}

// Streaming helpers (4-bit mode). Each input byte becomes two output bytes.
function encodeStream() {
    return new TransformStream({
        transform(chunk, controller) {
            controller.enqueue(encode(chunk));
        }
    });
}

function decodeStream() {
    let buf = new Uint8Array(0);
    return new TransformStream({
        transform(chunk, controller) {
            const merged = new Uint8Array(buf.length + chunk.length);
            merged.set(buf); merged.set(chunk, buf.length);
            const usable = merged.length - (merged.length % 2);
            if (usable > 0) controller.enqueue(decode(merged.slice(0, usable)));
            buf = merged.slice(usable);
        },
        flush(controller) {
            if (buf.length) throw new Error('bad length');
        }
    });
}

// Optional file header: 10 bytes with the magic "ECCF", version 2, one
// mode byte ('4', '6' for 64-bit, 'R' for 64-bit raw, or 'L' for
// 64-bit raw length-prefixed), and a 4-byte CRC-32 (little-endian) of the
// decoded content. Version 1 headers are
// 6 bytes and carry no hash.
const HEADER_SIZE = 10;
const HEADER_MAGIC = [0x45, 0x43, 0x43, 0x46];
const HEADER_VERSION = 2;
const LEGACY_VERSION = 1;
const MODE_CODES = { '4': 0x34, '64': 0x36, '64raw': 0x52, '64rawlen': 0x4C };
const CODE_MODES = { 0x34: '4', 0x36: '64', 0x52: '64raw', 0x4C: '64rawlen' };

function crc32(data) {
    let crc = 0xFFFFFFFF;
    for (let i = 0; i < data.length; i++) {
        crc ^= data[i];
        for (let k = 0; k < 8; k++) {
            crc = (crc & 1) ? (crc >>> 1) ^ 0xEDB88320 : (crc >>> 1);
        }
    }
    return (crc ^ 0xFFFFFFFF) >>> 0;
}

function headerFor(mode, hash = 0) {
    if (!Object.prototype.hasOwnProperty.call(MODE_CODES, mode)) {
        throw new Error('unknown mode');
    }
    const h = new Uint8Array(HEADER_SIZE);
    h[0] = HEADER_MAGIC[0]; h[1] = HEADER_MAGIC[1];
    h[2] = HEADER_MAGIC[2]; h[3] = HEADER_MAGIC[3];
    h[4] = HEADER_VERSION;
    h[5] = MODE_CODES[mode];
    h[6] = hash & 0xFF;
    h[7] = (hash >>> 8) & 0xFF;
    h[8] = (hash >>> 16) & 0xFF;
    h[9] = (hash >>> 24) & 0xFF;
    return h;
}

function addHeader(mode, input) {
    const header = headerFor(mode, 0);
    const out = new Uint8Array(HEADER_SIZE + input.length);
    out.set(header, 0);
    out.set(input, HEADER_SIZE);
    return out;
}

function encodeWithHeader(mode, input) {
    const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
    let encoded;
    if (mode === '4') encoded = encode(bytes);
    else if (mode === '64') encoded = encode64(bytes);
    else if (mode === '64raw') encoded = encode64Raw(bytes);
    else if (mode === '64rawlen') encoded = encode64RawLen(bytes);
    else throw new Error('unknown mode');
    let hashInput = bytes;
    if (mode === '64raw') {
        const pad = (8 - (bytes.length % 8)) % 8;
        const padded = new Uint8Array(bytes.length + pad);
        padded.set(bytes);
        hashInput = padded;
    }
    const hash = crc32(hashInput);
    const header = headerFor(mode, hash);
    const out = new Uint8Array(header.length + encoded.length);
    out.set(header, 0);
    out.set(encoded, header.length);
    return out;
}

function decodeWithHeader(input, mode) {
    const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
    const header = readHeader(bytes);
    let expectedHash = 0;
    let payload = bytes;
    let actualMode = mode;
    if (header !== null) {
        actualMode = header.mode;
        payload = header.data;
        expectedHash = header.hash || 0;
    }
    if (!['4', '64', '64raw', '64rawlen'].includes(actualMode)) {
        throw new Error('mode required when there is no header');
    }
    let decoded;
    if (actualMode === '4') decoded = decode(payload);
    else if (actualMode === '64') decoded = decode64(payload);
    else if (actualMode === '64raw') decoded = decode64Raw(payload);
    else decoded = decode64RawLen(payload);
    if (expectedHash) {
        const calc = crc32(decoded);
        if (calc !== expectedHash) throw new Error('bad content hash');
    }
    return decoded;
}

function readHeader(input) {
    if (!(input instanceof Uint8Array)) input = new Uint8Array(input);
    if (input.length < 6
        || input[0] !== HEADER_MAGIC[0] || input[1] !== HEADER_MAGIC[1]
        || input[2] !== HEADER_MAGIC[2] || input[3] !== HEADER_MAGIC[3]) {
        return null;
    }
    const version = input[4];
    if (version !== LEGACY_VERSION && version !== HEADER_VERSION) {
        throw new Error('bad header version');
    }
    const mode = CODE_MODES[input[5]];
    if (!mode) throw new Error('bad header mode');
    let offset = 6;
    let hash = 0;
    if (version === HEADER_VERSION) {
        if (input.length < HEADER_SIZE) throw new Error('bad header');
        offset = HEADER_SIZE;
        hash = (input[6] | (input[7] << 8) | (input[8] << 16) | (input[9] << 24)) >>> 0;
    }
    return { mode, version, hash, data: input.subarray(offset) };
}


module.exports = { ECC4_ENCODE, decode4, encode, decode, decodeWithStats, encode64Value, decode64Value, encode64, decode64, encode64Raw, decode64Raw, decode64WithStats, decode64RawWithStats, encode64RawLen, decode64RawLen, decode64RawLenWithStats, encodeStream, decodeStream, HEADER_SIZE, crc32, headerFor, addHeader, encodeWithHeader, decodeWithHeader, readHeader };
