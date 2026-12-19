// Optional WebAssembly fast path for the C codec. The pure JavaScript binding in
// ecc.js stays as the fallback when WASM cannot load.

import { loadWasmModule } from './wasm/loader.js';

let mod = null;
let loading = null;

export function initWasm() {
  if (mod) return Promise.resolve(true);
  if (!loading) {
    loading = loadWasmModule()
      .then((instance) => { mod = instance; return true; })
      .catch(() => { mod = null; loading = null; return false; });
  }
  return loading;
}

export function wasmReady() {
  return mod !== null;
}

function readStats(ptr) {
  const base = ptr >>> 2;
  return {
    bytes: mod.HEAPU32[base],
    correctedBits: mod.HEAPU32[base + 1],
    uncorrectable: mod.HEAPU32[base + 2],
  };
}

export function wasmEncode(mode, input) {
  if (!mod) throw new Error('wasm not ready');
  let outLen;
  if (mode === '4') outLen = mod._ecc_encoded_size(input.length);
  else if (mode === '64') outLen = mod._ecc64_encoded_size(input.length);
  else outLen = mod._ecc64_raw_encoded_size(input.length);
  if (outLen === 0 && input.length !== 0) throw new Error('size overflow');
  let inPtr = 0;
  let outPtr = 0;
  try {
    inPtr = mod._malloc(input.length || 1);
    if (!inPtr) throw new Error('out of memory');
    if (input.length) mod.HEAPU8.set(input, inPtr);
    outPtr = mod._malloc(outLen || 1);
    if (!outPtr) throw new Error('out of memory');
    let rc;
    if (mode === '4') rc = mod._ecc_encode_buffer(inPtr, input.length, outPtr);
    else if (mode === '64') rc = mod._ecc64_encode_buffer(inPtr, input.length, outPtr);
    else rc = mod._ecc64_encode_buffer_raw(inPtr, input.length, outPtr);
    if (rc !== 0) throw new Error('encode failed');
    return mod.HEAPU8.slice(outPtr, outPtr + outLen);
  } finally {
    if (inPtr) mod._free(inPtr);
    if (outPtr) mod._free(outPtr);
  }
}

export function wasmDecode(mode, input) {
  if (!mod) throw new Error('wasm not ready');
  let outCap;
  if (mode === '4') {
    if (input.length % 2 !== 0) throw new Error('bad length');
    outCap = input.length / 2;
  } else if (mode === '64') {
    if (input.length === 0 || input.length % 9 !== 0) throw new Error('bad length');
    outCap = mod._ecc64_decoded_capacity(input.length);
  } else {
    if (input.length % 9 !== 0) throw new Error('bad length');
    outCap = mod._ecc64_raw_decoded_capacity(input.length);
  }
  let inPtr = 0;
  let outPtr = 0;
  let writtenPtr = 0;
  let badPtr = 0;
  let statsPtr = 0;
  try {
    inPtr = mod._malloc(input.length || 1);
    if (!inPtr) throw new Error('out of memory');
    if (input.length) mod.HEAPU8.set(input, inPtr);
    outPtr = mod._malloc(outCap || 1);
    writtenPtr = mod._malloc(4);
    badPtr = mod._malloc(4);
    statsPtr = mod._malloc(12);
    if (!outPtr || !writtenPtr || !badPtr || !statsPtr) throw new Error('out of memory');
    mod.HEAPU32[writtenPtr >>> 2] = 0;
    mod.HEAPU32[badPtr >>> 2] = 0;
    mod.HEAPU32[statsPtr >>> 2] = 0;
    mod.HEAPU32[(statsPtr >>> 2) + 1] = 0;
    mod.HEAPU32[(statsPtr >>> 2) + 2] = 0;
    let rc;
    if (mode === '4') {
      rc = mod._ecc_decode_buffer_stats(inPtr, input.length, outPtr, badPtr, statsPtr);
    } else if (mode === '64') {
      rc = mod._ecc64_decode_buffer_stats(inPtr, input.length, outPtr, writtenPtr, badPtr, statsPtr);
    } else {
      rc = mod._ecc64_decode_buffer_raw_stats(inPtr, input.length, outPtr, writtenPtr, badPtr, statsPtr);
    }
    if (rc !== 0) {
      const err = new Error('uncorrectable');
      err.badIndex = mod.HEAPU32[badPtr >>> 2];
      throw err;
    }
    const stats = readStats(statsPtr);
    const written = mode === '4' ? outCap : mod.HEAPU32[writtenPtr >>> 2];
    return { data: mod.HEAPU8.slice(outPtr, outPtr + written), stats };
  } finally {
    if (inPtr) mod._free(inPtr);
    if (outPtr) mod._free(outPtr);
    if (writtenPtr) mod._free(writtenPtr);
    if (badPtr) mod._free(badPtr);
    if (statsPtr) mod._free(statsPtr);
  }
}
