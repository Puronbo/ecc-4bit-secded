# ECC

A small C library and command-line tool for a 4-bit SECDED code.

The code takes 4 data bits and adds 4 check bits. It corrects any single-bit
error and detects any double-bit error. It is an extended Hamming [8,4] code.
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
errors, buffers, statistics, invalid arguments, and the command-line tool.
`make sanitize` runs the unit test and the fuzz test with AddressSanitizer
and UndefinedBehaviorSanitizer.

## Use

```sh
./ecc encode input.bin output.ecc
./ecc decode output.ecc restored.bin
```

`-` means stdin or stdout:

```sh
printf 'hello' | ./ecc encode - - | ./ecc decode - -
```

Inject one bit error:

```sh
./ecc flip output.ecc broken.ecc 3 5
```

The arguments are input, output, byte index, and bit index (0..7).

`decode` prints a summary to stderr:

```
decode: 6 bytes, 1 corrected bit
```

An uncorrectable word makes `decode` exit with status 1. It prints the output
byte index and does not write an output file. For a regular output file, the
commands write a temporary file and rename it only on success. Output to
stdout can be partial after an error.

The `encode` and `decode` commands stream in 64 KiB chunks. The `flip`
command reads the whole file because it needs random access.

## API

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
```

## Install

The CMake build installs the library, the header, a CMake package, and a
pkg-config file. A test consumer can use it with:

```cmake
find_package(ecc 1.0 REQUIRED)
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

## Limits

- Each input byte becomes two output bytes. The 4-to-8 code must double the
  size. A code with more data bits, such as a 64-bit SECDED, is needed to
  reduce the size cost.
- A 3-bit error can be miscorrected. SECDED only promises single-bit
  correction and double-bit detection.
- The `flip` command reads the whole file. `encode` and `decode` stream.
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
