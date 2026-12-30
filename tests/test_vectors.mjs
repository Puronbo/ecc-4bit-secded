import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  encode, decode, encode64, decode64, encode64Raw, decode64Raw,
  ECC4_ENCODE, encode64Value, decode64Value, decode4,
  HEADER_SIZE, crc32, headerFor, addHeader, readHeader,
} from '../bindings/js/ecc.js';

const vectors = JSON.parse(readFileSync(new URL('./vectors.json', import.meta.url), 'utf8'));
const hex = (text) => Uint8Array.from(Buffer.from(text, 'hex'));
const toHex = (bytes) => Buffer.from(bytes).toString('hex');

for (const item of vectors.ecc4) {
  assert.equal(ECC4_ENCODE[item.data], item.code);
  assert.equal(encode(Uint8Array.of(item.data))[0], item.code);
  assert.equal(decode4(item.code).data, item.data);
  for (let bit = 0; bit < 8; bit++) {
    const result = decode4(item.code ^ (1 << bit));
    assert.ok(result && result.data === item.data && result.corrected && result.pos === bit + 1);
  }
}

for (const item of vectors.ecc64) {
  const value = BigInt(item.value);
  const code = hex(item.code);
  assert.equal(toHex(encode64Value(value)), item.code);
  assert.equal(decode64Value(code), value);
  for (let bit = 0; bit < 72; bit++) {
    const bad = new Uint8Array(code);
    bad[bit >> 3] ^= 1 << (bit & 7);
    assert.equal(decode64Value(bad), value);
  }
}

{
  const c = vectors.corruption4;
  const bad = c.code ^ (1 << c.bit);
  assert.equal(bad, c.corrupted);
  const result = decode4(bad);
  assert.deepEqual(result, { data: c.data, corrected: true, pos: c.position });
}

{
  const c = vectors.corruption64;
  const code = hex(c.code);
  assert.equal(toHex(encode64Value(BigInt(c.value))), c.code);
  code[c.byte] ^= c.mask;
  assert.equal(decode64Value(code), BigInt(c.value));
}

for (const item of vectors.buffers.ecc4) {
  const input = hex(item.input);
  const encoded = hex(item.encoded);
  assert.equal(toHex(encode(input)), item.encoded);
  assert.equal(toHex(decode(encoded)), item.input);
}

for (const item of vectors.buffers.ecc64) {
  const input = hex(item.input);
  const encoded = hex(item.encoded);
  assert.equal(toHex(encode64(input)), item.encoded);
  assert.equal(toHex(decode64(encoded)), item.input);
}

for (const item of vectors.buffers.ecc64raw) {
  const input = hex(item.input);
  const encoded = hex(item.encoded);
  const decoded = hex(item.decoded);
  assert.equal(toHex(encode64Raw(input)), item.encoded);
  assert.equal(toHex(decode64Raw(encoded)), item.decoded);
  assert.equal(toHex(decode64Raw(encoded)), toHex(decoded));
}

for (const item of vectors.headers) {
  const encoded = hex(item.encoded);
  const wrapped = hex(item.wrapped);
  const hash = item.hash >>> 0;
  const header = headerFor(item.mode, hash);
  const expected = new Uint8Array(HEADER_SIZE + encoded.length);
  expected.set(header, 0);
  expected.set(encoded, HEADER_SIZE);
  assert.equal(toHex(expected), item.wrapped);
  const rh = readHeader(wrapped);
  assert.ok(rh);
  assert.equal(rh.mode, item.mode);
  assert.equal(rh.version, 2);
  assert.equal(rh.hash, hash);
  assert.equal(toHex(rh.data), item.encoded);
  // crc32 over decoded output (padded for 64raw)
  let hashInput = hex(item.input);
  if (item.mode === '64raw') {
    const pad = (8 - (hashInput.length % 8)) % 8;
    const padded = new Uint8Array(hashInput.length + pad);
    padded.set(hashInput);
    hashInput = padded;
  }
  assert.equal(crc32(hashInput), hash);
}

console.log('PASS: shared test vectors (JS)');
