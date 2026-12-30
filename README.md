# ECC

Try the live demo: https://ecc-web-demo-u98wjf-preview.freebuff.site

A small C library and command-line tool with two SECDED codes.

- **4-bit mode**: 4 data bits and 4 check bits in one byte. It is an extended
  Hamming [8,4] code. Each input byte becomes two bytes (2x size).
- **64-bit mode**: 64 data bits and 8 check bits in 9 bytes. It is a reduced
  size cost: 1 extra byte for each 8 input bytes (12.5%), plus a 9-byte length
  word per buffer.

Both codes correct any single-bit error and detect any double-bit error.
A third format, `64rawlen`, adds an 8-byte length prefix inside the 64-bit raw
code. The exact bit order and test vectors are in [SPEC.md](SPEC.md).

## Try it

- **Web demo**: open https://ecc-web-demo-u98wjf-preview.freebuff.site. It
  works offline after the first load and can be installed as an app. All data
  stays in your browser; nothing is uploaded.
- **npm package**: `npm install ecc-secded` gives the ES module, the CommonJS
  build, TypeScript types, and the `ecc-secded` command-line tool.
- **Browser extension**: load the unpacked folder
  [extensions/browser](extensions/browser) in Chrome (Extensions → Developer
  mode → Load unpacked) or Firefox (`about:debugging` → This Firefox → Load
  Temporary Add-on → `manifest.json`). It adds context-menu encode and decode
  actions, a popup, and keyboard shortcuts. It works on local data only.

## JavaScript and npm

The pure JavaScript binding is in [bindings/js](bindings/js). It includes an
ES module, a CommonJS build, TypeScript types, correction-position helpers,
file-header helpers, and an `ecc-secded` command-line tool. See
[bindings/js/README.md](bindings/js/README.md). The JavaScript CLI, web demo,
and browser extension write a 6-byte header with the mode when they encode,
and decoders use the header mode automatically. `--raw` keeps the legacy raw
format. The C CLI writes a header with `--header` and reads it automatically.
The C, C++, Python, and Go bindings also provide header helpers, decode stats,
and repair helpers built on the C core. See [SPEC.md](SPEC.md) for the header
layout.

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
a size/speed comparison, mode auto-detect, and chunked file processing in a
Web Worker with progress and cancel. It loads a WebAssembly build of the C
codec when available and falls back to pure JavaScript. On 1 MB of 64-bit
data, decode is about 130 times faster than the pure JavaScript binding in a
local benchmark. The browser extension is in
[extensions/browser](extensions/browser). It uses the saved default mode for
context-menu actions, supports all four code modes (including `64rawlen`),
shows corrected bit positions, and has keyboard shortcuts (`Alt+Shift+E` for the popup and
`Alt+Shift+D` for the demo). Its manifest uses a strict extension CSP and
minimal permissions.

## Browser tests

Playwright tests in [tests/browser](tests/browser) load the web demo and the
unpacked extension in Chromium. They check text encode and decode, mode
auto-detect, file download, the PWA manifest and service worker, and the
extension popup actions. Run them with:

```sh
cd tests/browser
npm install
npx playwright install chromium
npx playwright test
```

## WebAssembly

The WebAssembly build is in [bindings/wasm](bindings/wasm). It includes an ES
module wrapper with `encode` and `decode` for all three modes, and a Node
test. Build with `sh tools/build_wasm.sh` when Emscripten is installed, then
run `node bindings/wasm/test_wasm.mjs`. The build script also packs the
generated wasm binary into `site/wasm/chunks` for the web demo.

## Error handling limits

- Each code corrects one bit and detects two bits per codeword.
- A three-bit error can be miscorrected to a wrong value. ECC alone cannot tell.
- Files with a header carry a CRC-32 over the payload. After decode, the
  decoder hashes the result and reports a bad content hash on mismatch. This
  catches a miscorrection, but only when a header is present.
- The header itself is not ECC-protected. A damaged header causes rejection,
  not correction.
- Raw format cannot tell real trailing zeros from padding. Use buffer or
  rawlen format when the original size matters.

## Release automation

Pushing a `v*` tag runs `.github/workflows/release.yml`. The workflow builds
the C library, `.deb` package, and Python wheel. It also publishes the npm
package with provenance when the `NPM_TOKEN` repository secret is set.
Extension packages are attached to the GitHub release. If the Chrome and
Firefox store secrets are set, the workflow also uploads them to the Chrome
Web Store and Firefox Add-ons.
