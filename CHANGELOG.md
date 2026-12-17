# Changelog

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
