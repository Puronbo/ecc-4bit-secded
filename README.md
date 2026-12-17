# ECC

A small C library and command-line tool with two SECDED codes.

- **4-bit mode**: 4 data bits and 4 check bits in one byte. It is an extended
  Hamming [8,4] code. Each input byte becomes two bytes (2x size).
- **64-bit mode**: 64 data bits and 8 check bits in 9 bytes. It is a reduced
  size cost: 1 extra byte for each 8 input bytes (12.5%), plus a 9-byte length
  word per buffer.

Both codes correct any single-bit error and detect any double-bit error.
The exact bit order and test vectors are in [SPEC.md](SPEC.md).

## Layout

```
include/ecc.h          public API
src/ecc.c              codec
src/ecc_cli.c          command-line tool
tests/test_ecc.c       unit tests
tests/fuzz_ecc.c       deterministic fuzz test
tests/test_cli.sh      end-to-end command-line test
bindings/python/       ctypes binding and its test
SPEC.md                bit-level specification
CHANGELOG.md           release notes
```

## Build

```sh
make
```

Or with CMake:

```sh
cmake -S . -B build
cmake --build build
(cd build && ctest --output-on-failure)
```

## Test

```sh
make test
make sanitize
```

`make test` checks known vectors, all single-bit errors, all double-bit
errors, buffers, statistics, invalid arguments, and the command-line tool for
both modes. `make sanitize` runs the unit test and the fuzz test with
AddressSanitizer and UndefinedBehaviorSanitizer.

## Use

4-bit mode:

```sh
./ecc encode input.bin output.ecc
./ecc decode output.ecc restored.bin
```

64-bit mode:

```sh
./ecc encode64 input.bin output.e64
./ecc decode64 output.e64 restored.bin
```

64-bit raw mode (no length word):

```sh
./ecc encode64raw input.bin output.raw
./ecc decode64raw output.raw restored.raw
./ecc check64raw output.raw
```

The raw mode has no length word, so the last block is padded with zero bytes.
`decode64raw` writes whole 8-byte blocks and keeps that padding. The output
size is `ceil(input_size / 8) * 8` bytes.

Verify a file without writing output:

```sh
./ecc check output.ecc
./ecc check64 output.e64
```

Repair single-bit errors in an encoded file (scrub):

```sh
./ecc repair damaged.ecc fixed.ecc
./ecc repair64 damaged.e64 fixed.e64
```

The output is a valid encoded file of the same size. The input and output may
be the same path. If the file has an uncorrectable error, `repair` and
`repair64` exit with status 1 and write no output. The input file is not
changed.

`-` means stdin or stdout:

```sh
printf 'hello' | ./ecc encode - - | ./ecc decode - -
printf 'hello' | ./ecc encode64 - - | ./ecc decode64 - -
printf 'hello' | ./ecc encode64raw - - | ./ecc decode64raw - -
```

Inject one bit error:

```sh
./ecc flip output.ecc broken.ecc 3 5
```

The arguments are input, output, byte index, and bit index (0..7). `flip` works
on the encoded bytes of either mode.

`decode`, `check`, `decode64`, `check64`, `decode64raw`, `check64raw`,
`repair`, and `repair64` print a summary to stderr:

```
decode: 6 bytes, 1 corrected bit (byte 2 low position 4)
decode64: 6 bytes, 1 corrected bit (block 0 position 12)
repair: 12 bytes, 1 corrected bit (byte 2 low position 4)
```

For the 4-bit mode, the position is 1..8 in the low or high codeword. For the
64-bit mode, the position is 1..72 in a block codeword, or in the length word.
The command lists up to 16 positions, then says how many more. `repair` and
`repair64` report the size of the repaired encoded file. The other commands
report the decoded size.

An uncorrectable word makes `decode`, `check`, `decode64`, `check64`,
`decode64raw`, `check64raw`, `repair`, or `repair64` exit with status 1. It
prints the output byte index (for `repair` and `repair64`, the encoded byte
index). No output file is written. For a regular output file, the commands
write a temporary file and rename it only on success. Output to stdout can be
partial after an error.

The `encode`, `decode`, `encode64`, `decode64`, `encode64raw`, `decode64raw`,
`check`, `check64`, `check64raw`, `repair`, and `repair64` commands stream in
64 KiB chunks. The `flip` command reads the whole file because it needs random
access.

## API

4-bit mode:

```c
uint8_t ecc_encode(uint8_t data);
int ecc_decode(uint8_t codeword, uint8_t *data, int *corrected, int *error_pos);
size_t ecc_encoded_size(size_t input_size);
int ecc_encode_buffer(const uint8_t *input, size_t input_size, uint8_t *output);
int ecc_decode_buffer(const uint8_t *input, size_t input_size, uint8_t *output,
                      size_t *bad_index);
int ecc_decode_buffer_stats(const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t *bad_index,
                            ecc_decode_stats *stats);

/* Detailed decode: call on_corrected for each corrected bit. */
typedef void (*ecc_corrected_fn)(void *context, size_t index, int bit_pos);
int ecc_decode_buffer_cb(const uint8_t *input, size_t input_size,
                         uint8_t *output, size_t *bad_index,
                         ecc_decode_stats *stats,
                         ecc_corrected_fn on_corrected, void *context);
```

64-bit mode:

```c
void ecc64_encode(uint64_t data, uint8_t codeword[ECC64_CODE_BYTES]);
int ecc64_decode(const uint8_t codeword[ECC64_CODE_BYTES], uint64_t *data,
                 int *corrected, int *error_pos);
size_t ecc64_encoded_size(size_t input_size);
size_t ecc64_decoded_capacity(size_t encoded_size);
int ecc64_encode_buffer(const uint8_t *input, size_t input_size,
                        uint8_t *output);
int ecc64_decode_buffer(const uint8_t *input, size_t input_size,
                        uint8_t *output, size_t *written, size_t *bad_index);
int ecc64_decode_buffer_stats(const uint8_t *input, size_t input_size,
                              uint8_t *output, size_t *written,
                              size_t *bad_index, ecc_decode_stats *stats);
int ecc64_decode_buffer_cb(const uint8_t *input, size_t input_size,
                           uint8_t *output, size_t *written,
                           size_t *bad_index, ecc_decode_stats *stats,
                           ecc_corrected_fn on_corrected, void *context);

/* 64-bit raw format: no length word, last block zero-padded. */
size_t ecc64_raw_encoded_size(size_t input_size);
size_t ecc64_raw_decoded_capacity(size_t encoded_size);
int ecc64_encode_buffer_raw(const uint8_t *input, size_t input_size,
                            uint8_t *output);
int ecc64_decode_buffer_raw(const uint8_t *input, size_t input_size,
                            uint8_t *output, size_t *written,
                            size_t *bad_index);
int ecc64_decode_buffer_raw_stats(const uint8_t *input, size_t input_size,
                                  uint8_t *output, size_t *written,
                                  size_t *bad_index,
                                  ecc_decode_stats *stats);
int ecc64_decode_buffer_raw_cb(const uint8_t *input, size_t input_size,
                               uint8_t *output, size_t *written,
                               size_t *bad_index, ecc_decode_stats *stats,
                               ecc_corrected_fn on_corrected, void *context);
```

The callback receives a 0-based codeword index and a bit position. In 4-bit
mode, codeword `2*i` is the low codeword of output byte `i` and codeword
`2*i+1` is the high codeword. In 64-bit buffer mode, payload codewords are
`0..blocks-1` and the length word has index `blocks`. In raw mode, the index
is the block number and there is no length word.

## Install

With `make`:

```sh
make install PREFIX=/usr/local
```

`DESTDIR` is also supported.

With CMake, the build installs the library, the header, a CMake package, and a
pkg-config file. A test consumer can use it with:

```cmake
find_package(ecc 1.2 REQUIRED)
target_link_libraries(app PRIVATE ecc::ecc)
```

## Portability

The core uses only byte operations. Host byte order does not change the
result. It is tested with GCC 13, Clang through Zig, and TinyCC on x86-64,
with a 32-bit x86 build and a big-endian s390x build under QEMU.

## Python

```sh
make shared
python3 bindings/python/test_ecc.py
```

The binding has helpers for both modes: `encode`/`decode`,
`encode_bytes`/`decode_bytes`, `encode64`/`decode64`,
`encode_bytes64`/`decode_bytes64`, and
`encode_bytes64_raw`/`decode_bytes64_raw`.

## Limits

- The 4-bit code doubles the size. Use the 64-bit mode for large data. It
  adds one byte per 8 data bytes and one 9-byte length word.
- A 3-bit error can be miscorrected. SECDED only promises single-bit
  correction and double-bit detection.
- The `flip` command reads the whole file. The other commands stream.
- The 64-bit length word and the data share the same code, so a bad length
  word is detected or corrected. A 3-bit error in the length word is still
  subject to the SECDED limit.
- The 64-bit raw format has no length word. Decode returns the zero padding
  of the last block. The caller must know the original size.
- This is not a replacement for ECC memory or a strong storage code.

## Continuous integration

`sh ./ci.sh` runs the native build, tests, sanitizers, CMake (if present), and
the Python binding. It skips compilers and platforms that are not installed.
These environment variables add more checks:

- `ECC_TCC`: path to a TinyCC binary.
- `ECC_ZIG`: path to a Zig binary. It provides the Clang frontend.
- `ECC_QEMU_I386`: path to a qemu-i386 binary for the 32-bit test.
- `ECC_QEMU_S390X`: path to a qemu-s390x binary for the big-endian test.

`.github/workflows/ci.yml` runs GCC, Clang, MSVC, macOS, and s390x on GitHub
Actions.

## License

MIT. See [LICENSE](LICENSE).
