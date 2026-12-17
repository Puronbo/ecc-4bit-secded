# ECC specification

Version 1.0.0.

## Code

The code carries 4 data bits and 4 check bits in one byte. It is an extended
Hamming [8,4] code. It corrects one bit and detects two bits.

## Bit order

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

## Encode

```
p1 = d1 XOR d2 XOR d4
p2 = d1 XOR d3 XOR d4
p3 = d2 XOR d3 XOR d4
p  = p1 XOR p2 XOR d1 XOR p3 XOR d2 XOR d3 XOR d4
```

`p` makes the number of one bits in the byte even.

A data byte becomes two codewords. The low nibble comes first. The high nibble
comes second.

## Decode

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

## Test vectors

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

## Buffer format

For input bytes `b0, b1, ..., bn-1`, the output is:

```
code(b0 & 0x0f), code(b0 >> 4), code(b1 & 0x0f), code(b1 >> 4), ...
```

The output is exactly twice the input size. The format is byte-based. Host
byte order does not change the result.
