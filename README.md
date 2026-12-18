# ECC

Try the live demo: https://ecc-web-demo-u98wjf-preview.freebuff.site

A small C library and command-line tool with two SECDED codes.

- **4-bit mode**: 4 data bits and 4 check bits in one byte. It is an extended
  Hamming [8,4] code. Each input byte becomes two bytes (2x size).
- **64-bit mode**: 64 data bits and 8 check bits in 9 bytes. It is a reduced
  size cost: 1 extra byte for each 8 input bytes (12.5%), plus a 9-byte length
  word per buffer.

Both codes correct any single-bit error and detect any double-bit error.
The exact bit order and test vectors are in [SPEC.md](SPEC.md).

## JavaScript and npm

The pure JavaScript binding is in [bindings/js](bindings/js). It includes an
ES module, a CommonJS build, TypeScript types, correction-position helpers,
and an `ecc-secded` command-line tool. See
[bindings/js/README.md](bindings/js/README.md).

The shared test vectors in [tests/vectors.json](tests/vectors.json) are used by
the C, Python, JavaScript, and Go tests. Run them with:

```sh
make test-vectors
node tests/test_vectors.mjs
make shared && python3 tests/test_vectors.py
```

## Web demo and extension

The browser demo is in [site](site). It includes a service worker with offline
fallback, installable app manifest with icons, correction results in the UI,
a size/speed comparison, and a Web Worker for files of 256 KiB or more. The
browser extension is in
[extensions/browser](extensions/browser). It uses the saved default mode for
context-menu actions, supports all three code modes, shows corrected bit
positions, and has keyboard shortcuts (`Alt+Shift+E` for the popup and
`Alt+Shift+D` for the demo). Its manifest uses a strict extension CSP and
minimal permissions.

## WebAssembly

The WebAssembly build is in [bindings/wasm](bindings/wasm). It includes a
build script, an ES module wrapper with `encode` and `decode` for all three
modes, and a Node test. Build with `sh tools/build_wasm.sh` when Emscripten is
installed, then run `node bindings/wasm/test_wasm.mjs`.

## Release automation

Pushing a `v*` tag runs `.github/workflows/release.yml`. The workflow builds
the C library, `.deb` package, and Python wheel. It also publishes the npm
package with provenance when the `NPM_TOKEN` repository secret is set.
