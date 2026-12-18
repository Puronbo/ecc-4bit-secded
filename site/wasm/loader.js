// Loader for the packed WebAssembly build of the C codec.
import c0 from './chunks/chunk-0.js';
import c1 from './chunks/chunk-1.js';
import c2 from './chunks/chunk-2.js';
import c3 from './chunks/chunk-3.js';
import c4 from './chunks/chunk-4.js';
import c5 from './chunks/chunk-5.js';
import c6 from './chunks/chunk-6.js';

const CHUNKS = [c0, c1, c2, c3, c4, c5, c6];

function base64ToBytes(text) {
  const bin = atob(text);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

async function gunzip(bytes) {
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

export async function loadWasmModule() {
  const bytes = await gunzip(base64ToBytes(CHUNKS.join('')));
  let memory = null;
  const imports = {
    a: {
      a(requestedSize) {
        requestedSize >>>= 0;
        const oldSize = memory.buffer.byteLength;
        if (requestedSize <= oldSize) return true;
        if (requestedSize > 2147483648) return false;
        const pages = Math.ceil((requestedSize - oldSize) / 65536);
        try {
          memory.grow(pages);
          return true;
        } catch (err) {
          return false;
        }
      },
    },
  };
  const { instance } = await WebAssembly.instantiate(bytes, imports);
  const ex = instance.exports;
  memory = ex.b;
  const required = ['b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't'];
  for (const name of required) {
    if (ex[name] === undefined) throw new Error(`wasm export missing: ${name}`);
  }
  return {
    get HEAPU8() { return new Uint8Array(memory.buffer); },
    get HEAPU32() { return new Uint32Array(memory.buffer); },
    _ecc_encode: ex.c,
    _ecc_decode: ex.d,
    _ecc_encoded_size: ex.e,
    _ecc_encode_buffer: ex.f,
    _ecc_decode_buffer_stats: ex.g,
    _ecc_decode_buffer: ex.h,
    _ecc64_encoded_size: ex.i,
    _ecc64_decoded_capacity: ex.j,
    _ecc64_encode_buffer: ex.k,
    _ecc64_decode_buffer_stats: ex.l,
    _ecc64_decode_buffer: ex.m,
    _ecc64_raw_encoded_size: ex.n,
    _ecc64_raw_decoded_capacity: ex.o,
    _ecc64_encode_buffer_raw: ex.p,
    _ecc64_decode_buffer_raw_stats: ex.q,
    _ecc64_decode_buffer_raw: ex.r,
    _malloc: ex.s,
    _free: ex.t,
  };
}
