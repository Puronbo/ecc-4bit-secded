# Changelog

## Unreleased

- Web demo: stream large files in 1 MiB chunks with progress and cancel,
  auto-detect the mode, add drag-and-drop, paste/copy/clear actions, a PWA
  install button, an update notice, and mobile and accessibility fixes.
- Add `--json` output and `--mode auto` to the npm CLI, add TypeScript type
  tests, a Node 18/20/22/24 CI matrix, cross-tool interop tests, and a packed
  package install test.
- Move extension file work to a Web Worker, add check and repair actions,
  add mode auto-detect, add a Firefox manifest and extension build script,
  and add store listing and privacy notes.
- Release workflow builds Chrome and Firefox extension zips and attaches them
  to GitHub releases.

## 1.0.0

- Initial release: C library, CLI, 4-bit and 64-bit SECDED codes, JS/WASM
  bindings, Python and Go bindings, browser extension, and web demo.
