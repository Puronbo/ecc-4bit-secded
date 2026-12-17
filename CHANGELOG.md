# Changelog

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
