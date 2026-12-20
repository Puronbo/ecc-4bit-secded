# ECC specification

Version 1.3.0.

## 4-bit code

The code carries 4 data bits and 4 check bits in one byte. It is an extended
Hamming [8,4] code. It corrects one bit and detects two bits.

### Bit order

A data nibble has bits `d1` to `d4`. `d1` is the least significant bit.

| Codeword bit | Name |
|---|---|
| 0 | `p1` |
| 1 | `p2` |
| 2 | `d1` |
| 3 | `p3` |
| 4 | `d2` |
| 5 | `d3` |
| 6 | `d4` |
| 7 | `p` |

### Encode

```
p1 = d1 XOR d2 XOR d4
p2 = d1 XOR d3 XOR d4
p3 = d2 XOR d3 XOR d4
p  = p1 XOR p2 XOR d1 XOR p3 XOR d2 XOR d3 XOR d4
```

`p` makes the number of one bits in the byte even.

A data byte becomes two codewords. The low nibble comes first. The high nibble
comes second.

### Decode

```
c1 = p1 XOR d1 XOR d2 XOR d4
c2 = p2 XOR d1 XOR d3 XOR d4
c3 = p3 XOR d2 XOR d3 XOR d4
s  = 4*c3 + 2*c2 + c1
```

`s` is the syndrome. Let `odd` be the parity of the whole byte: 1 if the byte
has an odd number of one bits.

| Syndrome | Parity | Meaning | Action |
|---|---|---|---|
| 0 | even | no error | none |
| 0 | odd | bit 7 is wrong | flip bit 7 |
| not 0 | odd | bit `s-1` is wrong | flip bit `s-1` |
| not 0 | even | two or more bits are wrong | reject |

The decoder cannot tell a 3-bit error from a 1-bit error. It may correct a
3-bit error to a wrong value. This is a limit of SECDED.

### Test vectors

| Data | Codeword |
|---|---|
| `0x00` | `0x00` |
| `0x01` | `0x87` |
| `0x02` | `0x99` |
| `0x03` | `0x1e` |
| `0x04` | `0xaa` |
| `0x05` | `0x2d` |
| `0x06` | `0x33` |
| `0x07` | `0xb4` |
| `0x08` | `0x4b` |
| `0x09` | `0xcc` |
| `0x0a` | `0xd2` |
| `0x0b` | `0x55` |
| `0x0c` | `0xe1` |
| `0x0d` | `0x66` |
| `0x0e` | `0x78` |
| `0x0f` | `0xff` |

Example: data `0x05` gives codeword `0x2d`. Flip bit 3. The byte becomes
`0x25`. Decode returns data `0x05`, `corrected = 1`, and error position 4.

### Buffer format

For input bytes `b0, b1, ..., bn-1`, the output is:

```
code(b0 & 0x0f), code(b0 >> 4), code(b1 & 0x0f), code(b1 >> 4), ...
```

The output is exactly twice the input size. The format is byte-based. Host
byte order does not change the result.

## 64-bit code

The 64-bit mode carries 64 data bits and 8 check bits in one 9-byte codeword
(72 bits). It is an extended and shortened Hamming code. It corrects one bit
and detects two bits. The size cost is 9 bytes for each 8 input bytes
(12.5%), plus one 9-byte length word per buffer.

### Bit order

Bit `k` of a codeword is bit `k mod 8` of byte `k / 8` (little-endian bit
order in the 9-byte group).

Positions 1 to 71 form the Hamming part. Positions 1, 2, 4, 8, 16, 32, and
64 are the 7 check bits. Data bits `d1` to `d64` fill the other positions in
ascending order. `d1` is the least significant bit of the data value. Thus
`d` (1-based) goes to the `d`-th positive integer in 1..71 that is not a
power of two. Position 72 is the overall parity bit `p`.

For example, positions 3, 5, 6, and 7 hold `d1`, `d2`, `d3`, and `d4`. The
first byte of a codeword therefore matches the 4-bit code for the low nibble.

### Encode

```
check(position 2^k) = XOR of all bits at positions u in 1..71
                      where bit k of u is 1 and u != 2^k
p                   = XOR of bits at positions 1..71
```

`p` makes the number of one bits in all 72 bits even.

A buffer is split into 8-byte blocks. Bytes in a block are read as a
little-endian 64-bit value: byte 0 holds data bits 0..7. The last block is
padded with zero bytes. Each block becomes one 9-byte codeword. After the
blocks comes one length codeword. Its data value is the original input size
as a 64-bit unsigned integer. An empty input gives one length codeword, which
is 9 zero bytes.

### Decode

```
s   = XOR of positions u in 1..71 whose bit is 1
odd = parity of all 72 bits
```

| Syndrome `s` | `odd` | Meaning | Action |
|---|---|---|---|
| 0 | 0 | no error | none |
| 0 | 1 | bit 72 is wrong | flip bit 72 |
| 1..71 | 1 | bit `s` is wrong | flip bit `s` |
| not 0 | 0 | two or more bits are wrong | reject |
| 72..127 | 1 | impossible for one bit error | reject |

After correction, data bits are read from the non-check positions in
ascending order. As in the 4-bit code, a 3-bit error can be miscorrected.

### Test vectors

| Data | Codeword (9 bytes, hex) |
|---|---|
| `0x0000000000000000` | `000000000000000000` |
| `0x0000000000000001` | `070000000000000080` |
| `0x0000000000000005` | `2d0000000000000000` |
| `0x0123456789abcdef` | `fcde7935e259d14880` |
| `0xaaaaaaaaaaaaaaaa` | `d22a55d5aaaaaa2ad5` |
| `0xffffffffffffffff` | `ffffffffffffffffff` |

Example: data `0x05` gives codeword `2d 00 00 00 00 00 00 00 00`. Flip bit 3
of byte 0. Decode returns data `0x05`, `corrected = 1`, and error position 4.

### Buffer format

For input size `n`, the output is one 9-byte codeword per 8-byte block
(zero-padded last block) and then one 9-byte length codeword:

```
block(b0..b7), block(b8..b15), ..., block(last padded), length(n)
```

The output size is `(ceil(n / 8) + 1) * 9` bytes. Decode checks that the
length word fits the number of blocks: 0 for no blocks, or
`(blocks - 1) * 8 < n <= blocks * 8`. A bad length word or an uncorrectable
codeword makes decode fail. The format is byte-based. Host byte order does
not change the result.

The command-line `encode64` and `decode64` commands use this exact buffer
format as the file format.

### Raw buffer format

The raw format is the same sequence of 9-byte block codewords with no
length word:

```
block(b0..b7), block(b8..b15), ..., block(last padded)
```

The last block is padded with zero bytes. The output size is
`ceil(n / 8) * 9` bytes. Decode returns `blocks * 8` bytes, including the
zero padding, so it cannot tell the original size. An empty input gives an
empty output. Decode requires the input size to be a multiple of 9 bytes.

The command-line `encode64raw`, `decode64raw`, `check64raw`, and `repair64raw`
commands use this format as the file format.

### Raw length-prefixed format

The length-prefixed raw format applies the raw 64-bit code to an 8-byte length
prefix followed by the input data. The prefix is the input size as a 64-bit
unsigned integer in little-endian byte order. The rest of the format is the
same as the raw buffer format.

The command-line `encode64rawlen`, `decode64rawlen`, `check64rawlen`, and
`repair64rawlen` commands use this format. The header mode byte is `4C` (ASCII
`L`). Decode reads the prefix, checks that the stated size fits the decoded
blocks, and returns exactly that many data bytes.

## Buffer test vectors

4-bit buffer:

| Input (hex) | Encoded (hex) |
|---|---|
| `00 0f a5 5a ff 12` | `00 00 ff 00 2d d2 d2 2d ff ff 99 87` |
| empty | empty |

Example: flip bit 3 (mask `0x08`) of encoded byte 2. The byte `ff` becomes
`f7`. Decode returns the input, `corrected_bits = 1`, and corrected position
`byte 1 low position 4` (codeword index 2, bit position 4).

64-bit buffer, input `68 65 6c 6c 6f` ("hello", 5 bytes):

| Part | Bytes (hex) |
|---|---|
| block 0 | `c2 56 8c 0d db 1b 00 00 80` |
| length word (`5`) | `2d 00 00 00 00 00 00 00 00` |
| full buffer (18 bytes) | `c2 56 8c 0d db 1b 00 00 80 2d 00 00 00 00 00 00 00 00` |

64-bit raw, same input: `c2 56 8c 0d db 1b 00 00 80` (9 bytes). Decode
returns 8 bytes: `68 65 6c 6c 6f 00 00 00`.

Empty input gives one length codeword of 9 zero bytes (`00` 9 times) in the
64-bit buffer format, and an empty output in the raw format.

Error examples for input "hello":

- Buffer format, flip bit 4 (mask `0x10`) of encoded byte 0 (`c2` becomes
  `d2`). Decode returns "hello", `corrected_bits = 1`, and corrected position
  `block 0 position 5`.
- Buffer format, flip bit 4 and bit 0 of encoded byte 0 (`c2` becomes `d3`).
  Decode fails with an uncorrectable error. The bad block index is 0 (output
  byte 0).
- Raw format, flip bit 4 (mask `0x10`) of encoded byte 0 (`c2` becomes `d2`).
  Decode returns `68 65 6c 6c 6f 00 00 00`, `corrected_bits = 1`, and
  corrected position `block 0 position 5`.
- Raw format, flip bit 4 and bit 0 of encoded byte 0 (`c2` becomes `d3`).
  Decode fails with an uncorrectable error. The bad block index is 0.

## Streaming APIs

Chunk-based streaming is supported for 4-bit and 64-bit modes.

## File header

Encode tools can put a 10-byte header before the encoded data:

| Offset | Size | Value |
|---|---|---|
| 0 | 4 | magic `45 43 43 46` (ASCII `ECCF`) |
| 4 | 1 | version `02` (`01` is the legacy 6-byte header) |
| 5 | 1 | mode: `34` (`4` = 4-bit), `36` (`6` = 64-bit), `52` (`R` = 64-bit raw), `4C` (`L` = 64-bit raw, length-prefixed) |
| 6 | 4 | CRC-32 (little-endian) of the decoded content |

The header is not covered by ECC. A wrong version or mode byte is rejected as a
bad header; a wrong magic means the input has no header. When a header is
present, decoders use its mode and ignore the selected mode. Correction
positions, block counts, and data byte counts refer to the encoded payload
after the header. Repair keeps the header, and check prints the payload size.

The stored CRC-32 lets a decoder detect a 3-bit miscorrection: after decoding,
it hashes the result and reports a bad content hash on mismatch. Legacy version 1
headers carry no hash and are still read.

Raw data without a header stays valid. The JavaScript CLI, web demo, browser
extension, and all language bindings add the header when asked to encode with
it. The JavaScript CLI adds the header by default and writes raw output with
`--raw`. The C CLI adds the header with `--header` and writes raw output
without it. C CLI decode, check, and repair commands read a header
automatically, use its mode, and keep the header on repair. Decode and check
summary counts and corrected positions exclude the header.
