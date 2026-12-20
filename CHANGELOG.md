# Changelog

## Unreleased

- Add the `64rawlen` mode to the C CLI, Go, Python, C++, JavaScript, and
  WebAssembly bindings, and the web demo. It applies the 64-bit raw code to an
  8-byte little-endian length prefix plus the input, with header mode `4C`.
- Document `64rawlen` in `SPEC.md`, `README.md`, and `docs/API.md`. Add
  `docs/quantum-suicide-link.md`, a ranked note on the link between the code
  and the quantum-suicide thought experiment.

## 1.5.0 - 2026-12-18

- Add shared ECCF header helpers to the C core (`ecc_header_write`,
  `ecc_header_read`). The C CLI adds the header with `--header` and reads it
  automatically on decode, check, and repair. The C++, Python, and Go bindings
  now provide full encode/decode, stats, repair, and header helpers built on
  the C core.
- Add an optional 6-byte file header (magic `ECCF`, version 1, mode byte) to
  the JavaScript CLI, web demo, and browser extension. Encode adds the header
  by default, decoders use the header mode and keep it on repair, and `--raw`
  writes the legacy raw format. Add `addHeader`, `readHeader`, `headerFor`, and
  `HEADER_SIZE` to the JavaScript binding.

- Use the WebAssembly build of the C codec in the web demo when it loads, with
  the pure JavaScript binding as the fallback. The benchmark card now compares
  pure JS and WebAssembly on 1 MB.
- Fix 4-bit streaming decode to report correct codeword positions across chunk
  boundaries, and batch 64-bit streaming decode for the WebAssembly path.
- Fix large file downloads in the web demo: the worker stream now returns its
  output parts to the page.

- Add `decodeWithStats`, `decode64WithStats`, and `decode64RawWithStats` to
  the JavaScript binding. They return corrected bit positions and counts.
- Add the `ecc-secded` Node.js command-line tool to the npm package.
- Add shared cross-language test vectors and C, Python, JavaScript, and Go
  vector tests.
- Add malformed-input tests for the JavaScript binding.
- Add npm publish automation with provenance to the release workflow.
- Fix the browser extension to use the saved default mode for context-menu
  actions and handle all three code modes in the result page.
- Add extension icons, keyboard shortcuts, a demo link, strict extension CSP,
  input validation, and selection/file size limits.
- Add correction results to the web demo and process files of 256 KiB or more
  in a Web Worker.
- Add a size and speed comparison card to the web demo.
- Add PWA icons, offline fallback, cache cleanup, and a VM-based offline test
  for the web demo.
- Add a WebAssembly build script, ES module wrapper, Node test, and CI job.
- Fix the C++ wrapper test for the current header, fix the Go cgo build on
  current Go versions, and make the CLI and its tests work on Windows.
- Stream large files in chunks in the web demo with progress and cancel,
  add mode auto-detect, drag-and-drop, paste/copy/clear actions, mobile and
  accessibility fixes, and a PWA update notice and install button.
- Add `--json` output and `--mode auto` to the npm CLI, add TypeScript type
  tests, a Node 18/20/22/24 CI matrix, cross-tool interop tests, and a packed
  package install test.
- Move extension file work to a Web Worker, add check and repair actions,
  add mode auto-detect, add a Firefox manifest and extension build script,
  and add store listing and privacy notes.
- Release workflow builds Chrome and Firefox extension zips and attaches them
  to GitHub releases.
- Add Playwright browser tests for the web demo and the extension, and run
  them in CI.

## 1.4.0 - 2026-12-17

- Add streaming decode, repair, and 64-bit encode/decode APIs with bounded memory.
- Add buffer-level repair helpers and machine-readable error codes.
- Make the 4-bit codec table-driven.
- Add JavaScript binding and WebAssembly build notes.
- Add sanitizer and release workflows.

## 1.3.0 - 2026-12-17

- Make the 64-bit codec table-driven. Encoding is about 26 times faster and
  decoding is about 7 to 10 times faster on the test machine. The bit format
  is unchanged.
- Add `repair64raw` for the 64-bit raw format.
- Add `--version` and the `ECC_VERSION` macro.
- Extend the fuzz and property tests to cover the raw format, callbacks,
  and untrusted decoder input. Add a libFuzzer target (`make libfuzzer`).
- Add a benchmark (`make bench`).
- Add buffer test vectors to SPEC.md and the test suite.
- Add a header-only C++ wrapper in `include/ecc.hpp`.
- Add Python packaging (`pip install .`).
- Add a `.deb` package builder (`make deb`).

## 1.2.0 - 2026-12-17

- Add `repair` and `repair64` commands. They correct single-bit errors in
  encoded files and write a valid encoded copy. The input and output may be
  the same path.
- Add the 64-bit raw format with no length word: `ecc64_raw_encoded_size`,
  `ecc64_raw_decoded_capacity`, `ecc64_encode_buffer_raw`,
  `ecc64_decode_buffer_raw`, `ecc64_decode_buffer_raw_stats`, and
  `ecc64_decode_buffer_raw_cb`.
- Add `encode64raw`, `decode64raw`, and `check64raw` commands.
- Add `encode_bytes64_raw` and `decode_bytes64_raw` to the Python binding.

## 1.1.0 - 2026-12-17

- Add the 64-bit SECDED mode (9-byte codewords) to the library, CLI, and
  Python binding.
- Add `check` and `check64` commands. They verify encoded files and write no
  output.
- Add `ecc_decode_buffer_cb` and `ecc64_decode_buffer_cb` to report the
  position of each corrected bit.
- `decode`, `decode64`, `check`, and `check64` now list corrected bit
  positions in the summary.
- Add `make install` with `PREFIX` and `DESTDIR` support.

## 1.0.0

- Initial 4-bit SECDED codec, CLI, tests, CMake package, and Python binding.
