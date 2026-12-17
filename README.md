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
