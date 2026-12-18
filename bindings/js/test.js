import { encode, decode, encode64, decode64, encode64Raw, decode64Raw, decodeWithStats, decode64WithStats, decode64RawWithStats, ECC4_ENCODE, encode64Value, decode64Value, decode4, HEADER_SIZE, addHeader, headerFor, readHeader } from './ecc.js';

function eq(a, b) {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
}

const input = new Uint8Array([0x68,0x65,0x6c,0x6c,0x6f]);
const enc = encode(input);
const dec = decode(enc);
console.log('4-bit round trip:', eq(dec, input));

const enc64 = encode64(input);
const dec64 = decode64(enc64);
console.log('64-bit round trip:', eq(dec64, input));

const raw = encode64Raw(input);
const rawDec = decode64Raw(raw);
console.log('64-bit raw length:', rawDec.length);

// error detection
const bad = new Uint8Array(enc64);
bad[0] ^= 0x10;
bad[0] ^= 0x01;
try { decode64(bad); console.log('ERROR: expected failure'); process.exit(1); }
catch (e) { console.log('64-bit double rejected'); }



// exhaustive 4-bit single-bit correction
for (let d = 0; d < 16; d++) {
    const code = ECC4_ENCODE[d];
    for (let bit = 0; bit < 8; bit++) {
        const broken = code ^ (1 << bit);
        const r = decode4(broken);
        if (!r || r.data !== d || !r.corrected) { console.log('JS 4-bit fail', d, bit); process.exit(1); }
    }
}

// exhaustive 64-bit single-bit correction
{
    const val = 0x0123456789ABCDEFn;
    const code = encode64Value(val);
    for (let bit = 0; bit < 72; bit++) {
        const broken = new Uint8Array(code);
        broken[bit >> 3] ^= 1 << (bit & 7);
        const got = decode64Value(broken);
        if (got !== val) { console.log('JS 64-bit fail', bit); process.exit(1); }
    }
}
console.log('PASS: js exhaustive single-bit');

console.log('PASS: js binding');

// property-based: round trip random bytes for all modes
function rnd(n) { const a = new Uint8Array(n); for (let i=0;i<n;i++) a[i]=Math.floor(Math.random()*256); return a; }
for (let t=0; t<200; t++) {
  const n = Math.floor(Math.random()*64);
  const data = rnd(n);
  if (!eq(decode(encode(data)), data)) { console.log('PROP FAIL 4-bit', n); process.exit(1); }
  if (!eq(decode64(encode64(data)), data)) { console.log('PROP FAIL 64-bit', n); process.exit(1); }
  if (n>0) {
    const raw = encode64Raw(data);
    const rawDec = decode64Raw(raw);
    if (rawDec.length !== Math.ceil(n/8)*8) { console.log('PROP FAIL raw len', n); process.exit(1); }
    for (let i=0;i<n;i++) if (rawDec[i]!==data[i]) { console.log('PROP FAIL raw data', n, i); process.exit(1); }
  }
}
console.log('PASS: js property round trips');

function expectThrow(fn, label) {
  try {
    fn();
  } catch (e) {
    return e;
  }
  console.log('ERROR: expected throw:', label);
  process.exit(1);
}

// Correction positions and stats.
{
  const data = new Uint8Array([0x05]);
  const encoded = encode(data);
  encoded[0] ^= 0x08;
  const r = decodeWithStats(encoded);
  if (!eq(r.data, data) || r.stats.bytes !== 1 || r.stats.correctedBits !== 1 ||
      r.corrections.length !== 1 || r.corrections[0].codeword !== 0 ||
      r.corrections[0].bit !== 4 || r.stats.uncorrectable !== 0) {
    console.log('ERROR: 4-bit stats'); process.exit(1);
  }
}
{
  const data = new TextEncoder().encode('hello');
  const encoded = encode64(data);
  encoded[0] ^= 0x10;
  encoded[encoded.length - 9] ^= 0x01;
  const r = decode64WithStats(encoded);
  if (!eq(r.data, data) || r.stats.bytes !== 5 || r.stats.correctedBits !== 2 ||
      r.corrections.length !== 2 || r.corrections[0].codeword !== 1 ||
      r.corrections[0].bit !== 1 || r.corrections[1].codeword !== 0 ||
      r.corrections[1].bit !== 5) {
    console.log('ERROR: 64-bit stats', JSON.stringify(r.corrections)); process.exit(1);
  }
}
{
  const data = new Uint8Array([0, 1, 2, 3, 4, 5, 6, 7, 8]);
  const encoded = encode64Raw(data);
  encoded[9] ^= 0x01;
  const r = decode64RawWithStats(encoded);
  if (r.data.length !== 16 || r.stats.bytes !== 16 || r.stats.correctedBits !== 1 ||
      r.corrections.length !== 1 || r.corrections[0].codeword !== 1 ||
      r.corrections[0].bit !== 1) {
    console.log('ERROR: 64-bit raw stats'); process.exit(1);
  }
}
{
  const empty = new Uint8Array(0);
  if (decodeWithStats(empty).data.length !== 0 || decodeWithStats(empty).stats.correctedBits !== 0) {
    console.log('ERROR: empty 4-bit stats'); process.exit(1);
  }
  if (decode64WithStats(encode64(empty)).data.length !== 0) {
    console.log('ERROR: empty 64-bit stats'); process.exit(1);
  }
  if (decode64RawWithStats(empty).data.length !== 0) {
    console.log('ERROR: empty 64-bit raw stats'); process.exit(1);
  }
}
console.log('PASS: js correction stats');

// Malformed input and double-bit rejection.
for (let d = 0; d < 16; d++) {
  const code = ECC4_ENCODE[d];
  for (let a = 0; a < 8; a++) {
    for (let b = a + 1; b < 8; b++) {
      const broken = code ^ (1 << a) ^ (1 << b);
      if (decode4(broken) !== null) {
        console.log('ERROR: 4-bit double accepted', d, a, b);
        process.exit(1);
      }
    }
  }
}
{
  const encoded = encode(new Uint8Array([0x05]));
  encoded[0] ^= 0x08;
  encoded[0] ^= 0x10;
  expectThrow(() => decode(encoded), '4-bit double');
  expectThrow(() => decodeWithStats(encoded), '4-bit double stats');
  expectThrow(() => decode(new Uint8Array([0])), '4-bit odd length');
  expectThrow(() => decodeWithStats(new Uint8Array([0])), '4-bit odd stats length');
}
{
  const input = new TextEncoder().encode('hello');
  expectThrow(() => decode64(new Uint8Array(0)), '64-bit empty');
  expectThrow(() => decode64(new Uint8Array(8)), '64-bit short');
  expectThrow(() => decode64(new Uint8Array(10)), '64-bit non-multiple');
  expectThrow(() => decode64WithStats(new Uint8Array(10)), '64-bit stats non-multiple');
  expectThrow(() => decode64Raw(new Uint8Array(1)), 'raw short');
  expectThrow(() => decode64Raw(new Uint8Array(10)), 'raw non-multiple');
  expectThrow(() => decode64RawWithStats(new Uint8Array(10)), 'raw stats non-multiple');

  // A length word that claims data without payload blocks.
  expectThrow(() => decode64(encode64Value(5n)), 'length word without blocks');
  expectThrow(() => decode64WithStats(encode64Value(5n)), 'length word without blocks stats');

  // A payload block with a length word that is too large or zero.
  const tooLarge = encode64(input);
  tooLarge.set(encode64Value(9n), tooLarge.length - 9);
  expectThrow(() => decode64(tooLarge), 'length word too large');
  expectThrow(() => decode64WithStats(tooLarge), 'length word too large stats');
  const zeroLength = encode64(input);
  zeroLength.set(encode64Value(0n), zeroLength.length - 9);
  expectThrow(() => decode64(zeroLength), 'length word zero with block');
  expectThrow(() => decode64WithStats(zeroLength), 'length word zero with block stats');

  // A double-bit error in a payload block and in the length word.
  const badBlock = encode64(input);
  badBlock[0] ^= 0x10;
  badBlock[0] ^= 0x01;
  expectThrow(() => decode64(badBlock), '64-bit payload double');
  expectThrow(() => decode64WithStats(badBlock), '64-bit payload double stats');
  const badLength = encode64(input);
  badLength[badLength.length - 9] ^= 0x01;
  badLength[badLength.length - 9] ^= 0x02;
  expectThrow(() => decode64(badLength), '64-bit length double');
  expectThrow(() => decode64WithStats(badLength), '64-bit length double stats');

  // Raw double-bit error.
  const raw = encode64Raw(input);
  const badRaw = new Uint8Array(raw);
  badRaw[0] ^= 0x10;
  badRaw[0] ^= 0x01;
  expectThrow(() => decode64Raw(badRaw), 'raw double');
  expectThrow(() => decode64RawWithStats(badRaw), 'raw double stats');
}
{
  // Syndrome 72 with odd parity is impossible for one-bit errors. It must be
  // rejected, not treated as a correction of the overall parity bit.
  const invalid = new Uint8Array(9);
  invalid[0] = 0x80;
  invalid[7] = 0x80;
  invalid[8] = 0x80;
  if (decode64Value(invalid) !== null) {
    console.log('ERROR: invalid syndrome accepted'); process.exit(1);
  }
  expectThrow(() => decode64Raw(invalid), 'invalid syndrome raw');
  expectThrow(() => decode64(invalid), 'invalid syndrome length word');
  expectThrow(() => decode64Value(new Uint8Array(8)), 'decode64Value short input');
  expectThrow(() => decode64Value(new Uint8Array(10)), 'decode64Value long input');
}
{
  // Random malformed codewords must return a value in range or null.
  for (let t = 0; t < 1000; t++) {
    const bytes = rnd(9);
    const value = decode64Value(bytes);
    if (value !== null && (value < 0n || value > 0xffffffffffffffffn)) {
      console.log('ERROR: value out of range'); process.exit(1);
    }
  }
}
console.log('PASS: js malformed input');
{
  // Optional file header: magic, version, and mode byte.
  for (const mode of ['4', '64', '64raw']) {
    const header = headerFor(mode);
    if (header.length !== HEADER_SIZE) { console.log('ERROR: header length'); process.exit(1); }
    const wrapped = addHeader(mode, new Uint8Array([1, 2, 3]));
    const parsed = readHeader(wrapped);
    if (parsed === null || parsed.mode !== mode || parsed.version !== 1) {
      console.log('ERROR: header round trip'); process.exit(1);
    }
    if (Array.from(parsed.data).join(',') !== '1,2,3') { console.log('ERROR: header data'); process.exit(1); }
  }
  if (readHeader(encode(input)) !== null) { console.log('ERROR: raw data has header'); process.exit(1); }
  expectThrow(() => headerFor('bad'), 'unknown header mode');
  const badVersion = addHeader('4', new Uint8Array(0));
  badVersion[4] = 2;
  expectThrow(() => readHeader(badVersion), 'bad header version');
  const badMode = addHeader('4', new Uint8Array(0));
  badMode[5] = 0x39;
  expectThrow(() => readHeader(badMode), 'bad header mode');
}
console.log('PASS: js file header');
