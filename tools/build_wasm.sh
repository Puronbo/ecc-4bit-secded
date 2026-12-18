#!/bin/sh
# Build the C library to WebAssembly using Emscripten.
# Requires emcc on PATH.
set -e
if ! command -v emcc >/dev/null 2>&1; then
  echo "emcc not found; install Emscripten first" >&2
  exit 1
fi
emcc src/ecc.c -Iinclude -O3 \
  -s MODULARIZE=1 -s EXPORT_ES6=1 -s ALLOW_MEMORY_GROWTH=1 \
  -s ENVIRONMENT='web,node,worker' \
  -s EXPORTED_FUNCTIONS='["_ecc_encode","_ecc_decode","_ecc_encode_buffer","_ecc_decode_buffer","_ecc_decode_buffer_stats","_ecc64_encode_buffer","_ecc64_decode_buffer","_ecc64_decode_buffer_stats","_ecc64_encode_buffer_raw","_ecc64_decode_buffer_raw","_ecc64_decode_buffer_raw_stats","_ecc_encoded_size","_ecc64_encoded_size","_ecc64_decoded_capacity","_ecc64_raw_encoded_size","_ecc64_raw_decoded_capacity","_malloc","_free"]' \
  -s EXPORTED_RUNTIME_METHODS='["HEAPU8","HEAPU32"]' \
  -o bindings/wasm/ecc.mjs
python3 tools/pack_site_wasm.py
echo "built bindings/wasm/ecc.mjs and bindings/wasm/ecc.wasm, packed into site/wasm/chunks"
