# ECC API Reference

This document describes the public C API declared in `include/ecc.h`.

## Version

- `ECC_VERSION` is `"1.5.0"`.

## Constants

- `ECC_DATA_BITS` = 4
- `ECC_CODE_BITS` = 8
- `ECC64_DATA_BITS` = 64
- `ECC64_CODE_BITS` = 72
- `ECC64_CODE_BYTES` = 9

## 4-bit mode

- `uint8_t ecc_encode(uint8_t data)`
  Encodes the low 4 bits of `data` into one 8-bit codeword.

- `int ecc_decode(uint8_t codeword, uint8_t *data, int *corrected, int *error_pos)`
  Decodes one codeword. Returns 0 on success (clean or single-bit corrected), -1 on double-bit error.

- `size_t ecc_encoded_size(size_t input_size)`
  Returns `input_size * 2`, or 0 on overflow.

- `int ecc_encode_buffer(const uint8_t *input, size_t input_size, uint8_t *output)`
  Encodes a byte buffer. Each input byte becomes two codewords.

- `int ecc_decode_buffer(...)`
  Decodes a buffer. Returns -1 on bad length, bad argument, or uncorrectable codeword.

- `int ecc_decode_buffer_stats(...)`
  Like decode_buffer, also fills `ecc_decode_stats`.

- `int ecc_decode_buffer_cb(...)`
  Like decode_buffer_stats, calls a callback for each corrected bit.

## 64-bit mode

- `void ecc64_encode(uint64_t data, uint8_t codeword[ECC64_CODE_BYTES])`
- `int ecc64_decode(const uint8_t codeword[ECC64_CODE_BYTES], uint64_t *data, int *corrected, int *error_pos)`
- `size_t ecc64_encoded_size(size_t input_size)`
- `size_t ecc64_decoded_capacity(size_t encoded_size)`
- `int ecc64_encode_buffer(...)`
- `int ecc64_decode_buffer(...)`
- `int ecc64_decode_buffer_stats(...)`
- `int ecc64_decode_buffer_cb(...)`

## 64-bit raw mode (no length word)

- `size_t ecc64_raw_encoded_size(size_t input_size)`
- `size_t ecc64_raw_decoded_capacity(size_t encoded_size)`
- `int ecc64_encode_buffer_raw(...)`
- `int ecc64_decode_buffer_raw(...)`
- `int ecc64_decode_buffer_raw_stats(...)`
- `int ecc64_decode_buffer_raw_cb(...)`

## 64-bit raw length-prefixed mode

This mode has no separate C functions. Encode an 8-byte little-endian length
prefix followed by the input with the raw buffer functions; decode the raw
buffer, read the prefix, and keep that many data bytes. The header mode is
`ECC_FILE_64RAWLEN` (code `4C`, ASCII `L`).

## Repair helpers

- `ecc_error_code ecc_repair_buffer(...)`
- `ecc_error_code ecc64_repair_buffer(...)`
- `ecc_error_code ecc64_repair_buffer_raw(...)`

## File header

- `ECC_HEADER_SIZE` = 10
- `ecc_file_mode`: `ECC_FILE_NONE`, `ECC_FILE_4`, `ECC_FILE_64`, `ECC_FILE_64RAW`, `ECC_FILE_64RAWLEN`
- `int ecc_header_write(uint8_t output[ECC_HEADER_SIZE], ecc_file_mode mode)`
  Writes the ECCF header. Returns `ECC_OK` or `ECC_ERROR_BAD_ARGUMENT`.
- `int ecc_header_read(const uint8_t *input, size_t input_size)`
  Returns the header mode, `ECC_FILE_NONE` when there is no header, or a
  negative error code (`ECC_ERROR_BAD_HEADER_VERSION`,
  `ECC_ERROR_BAD_HEADER_MODE`).

The header is not covered by ECC. Decode, check, and repair counts and
corrected positions refer to the payload after the header.

## Streaming APIs

See `include/ecc.h` for `ecc_decode_stream`, `ecc_repair_stream`,
`ecc64_encode_stream`, `ecc64_decode_stream`, and `ecc64_repair_stream`.
