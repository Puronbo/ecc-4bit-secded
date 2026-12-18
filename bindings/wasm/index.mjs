export const MODES = ['4', '64', '64raw'];

let modulePromise;

export function loadEcc() {
  if (!modulePromise) {
    modulePromise = import('./ecc.mjs')
      .then((mod) => mod.default())
      .catch((err) => {
        modulePromise = undefined;
        throw new Error(`WASM module not built; run sh tools/build_wasm.sh first (${err.message})`);
      });
  }
  return modulePromise;
}

function checkMode(mode) {
  if (!MODES.includes(mode)) throw new Error('unknown mode');
}

function alloc(mod, bytes) {
  const ptr = mod._malloc(bytes.length || 1);
  if (!ptr) throw new Error('out of memory');
  if (bytes.length) mod.HEAPU8.set(bytes, ptr);
  return ptr;
}

function readBytes(mod, ptr, len) {
  return mod.HEAPU8.slice(ptr, ptr + len);
}

function readStats(mod, ptr) {
  const base = ptr >>> 2;
  return {
    bytes: mod.HEAPU32[base],
    correctedBits: mod.HEAPU32[base + 1],
    uncorrectable: mod.HEAPU32[base + 2],
  };
}

function freeAll(mod, ...ptrs) {
  for (const ptr of ptrs) {
    if (ptr) mod._free(ptr);
  }
}

export async function encode(mode, bytes) {
  checkMode(mode);
  const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const mod = await loadEcc();
  let inPtr = 0;
  let outPtr = 0;
  try {
    inPtr = alloc(mod, input);
    let outLen;
    if (mode === '4') outLen = mod._ecc_encoded_size(input.length);
    else if (mode === '64') outLen = mod._ecc64_encoded_size(input.length);
    else outLen = mod._ecc64_raw_encoded_size(input.length);
    if (outLen === 0 && input.length !== 0) throw new Error('size overflow');
    outPtr = mod._malloc(outLen || 1);
    if (!outPtr) throw new Error('out of memory');

    let rc;
    if (mode === '4') rc = mod._ecc_encode_buffer(inPtr, input.length, outPtr);
    else if (mode === '64') rc = mod._ecc64_encode_buffer(inPtr, input.length, outPtr);
    else rc = mod._ecc64_encode_buffer_raw(inPtr, input.length, outPtr);
    if (rc !== 0) throw new Error('encode failed');
    return readBytes(mod, outPtr, outLen);
  } finally {
    freeAll(mod, inPtr, outPtr);
  }
}

export async function decode(mode, bytes) {
  checkMode(mode);
  const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const mod = await loadEcc();
  let inPtr = 0;
  let outPtr = 0;
  let writtenPtr = 0;
  let badPtr = 0;
  let statsPtr = 0;
  try {
    inPtr = alloc(mod, input);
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
    const stats = readStats(mod, statsPtr);
    const written = mode === '4' ? outCap : mod.HEAPU32[writtenPtr >>> 2];
    return { data: readBytes(mod, outPtr, written), stats };
  } finally {
    freeAll(mod, inPtr, outPtr, writtenPtr, badPtr, statsPtr);
  }
}
