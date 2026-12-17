# WebAssembly build

Install Emscripten, then run:

```sh
emcc ../../src/ecc.c -I../../include -O3 -s MODULARIZE=1 -s EXPORT_ES6=1 \
  -o ecc.mjs
```

The resulting module exposes the C API. A JavaScript wrapper can call
`_ecc_encode`, `_ecc_decode`, and the buffer functions.
