#!/bin/sh
# Build the C library to WebAssembly using Emscripten.
# Requires emcc on PATH.
set -e
if ! command -v emcc >/dev/null 2>&1; then
  echo "emcc not found; install Emscripten first" >&2
  exit 1
fi
emcc src/ecc.c -Iinclude -O3 -s MODULARIZE=1 -s EXPORT_ES6=1 \
  -s EXPORTED_FUNCTIONS='["_ecc_encode","_ecc_decode","_ecc_encode_buffer","_ecc_decode_buffer"]' \
  -o bindings/wasm/ecc.mjs
echo "built bindings/wasm/ecc.mjs"
