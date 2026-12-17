import { encode, decode, encode64, decode64, encode64Raw, decode64Raw, ECC4_ENCODE, encode64Value, decode64Value, decode4 } from './ecc.js';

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
