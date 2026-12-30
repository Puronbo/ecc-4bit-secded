import assert from 'node:assert/strict';
import { encode, decode } from './index.mjs';
import { encode as jsEncode, encode64, encode64Raw, encode64RawLen } from '../js/ecc.js';

const text = new TextEncoder().encode('hello world');

for (const mode of ['4', '64', '64raw', '64rawlen']) {
  const encoded = await encode(mode, text);
  const expected = mode === '4'
    ? jsEncode(text)
    : mode === '64' ? encode64(text)
    : mode === '64raw' ? encode64Raw(text) : encode64RawLen(text);
  assert.deepEqual(Array.from(encoded), Array.from(expected), `${mode} encoding matches JS`);

  const decoded = await decode(mode, encoded);
  assert.equal(decoded.stats.correctedBits, 0);
  if (mode === '64raw') {
    assert.equal(decoded.data.length, Math.ceil(text.length / 8) * 8);
    assert.deepEqual(Array.from(decoded.data.subarray(0, text.length)), Array.from(text));
  } else {
    assert.deepEqual(Array.from(decoded.data), Array.from(text));
  }
}

const broken4 = await encode('4', new Uint8Array([5]));
broken4[0] ^= 0x08;
const fixed4 = await decode('4', broken4);
assert.equal(fixed4.data[0], 5);
assert.equal(fixed4.stats.correctedBits, 1);

const broken64 = await encode('64', text);
broken64[0] ^= 0x10;
const fixed64 = await decode('64', broken64);
assert.deepEqual(Array.from(fixed64.data), Array.from(text));
assert.equal(fixed64.stats.correctedBits, 1);

const brokenRaw = await encode('64raw', text);
brokenRaw[0] ^= 0x10;
const fixedRaw = await decode('64raw', brokenRaw);
assert.deepEqual(Array.from(fixedRaw.data.subarray(0, text.length)), Array.from(text));
assert.equal(fixedRaw.stats.correctedBits, 1);

const bad = await encode('4', new Uint8Array([5]));
bad[0] ^= 0x03;
await assert.rejects(() => decode('4', bad), /uncorrectable/);

await assert.rejects(() => decode('4', new Uint8Array([1])), /bad length/);
await assert.rejects(() => decode('64', new Uint8Array([1, 2])), /bad length/);
await assert.rejects(() => decode('64raw', new Uint8Array([1, 2])), /bad length/);
await assert.rejects(() => encode('bad', text), /unknown mode/);

assert.equal((await encode('4', new Uint8Array(0))).length, 0);
assert.equal((await encode('64', new Uint8Array(0))).length, 9);
assert.equal((await encode('64raw', new Uint8Array(0))).length, 0);
assert.equal((await decode('64', await encode('64', new Uint8Array(0)))).data.length, 0);
assert.equal((await decode('64raw', new Uint8Array(0))).data.length, 0);

console.log('PASS: WASM encode/decode matches JS binding and repairs single-bit errors');
