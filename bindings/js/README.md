# ecc-secded

Pure JavaScript SECDED error-correcting codes, ported from the `ecc` C
library. Two codes:

- **4-bit mode**: extended Hamming [8,4]. Each input byte becomes two bytes.
- **64-bit mode**: 64 data bits + 8 check bits in 9 bytes. Adds ~12.5%.

Both correct any single-bit error and detect any double-bit error.

## Install

```sh
npm install ecc-secded
```

Or copy `ecc.js` into your project. No dependencies.

## Use

```js
import { encode, decode, encode64, decode64, encode64Raw, decode64Raw } from 'ecc-secded';

const data = new Uint8Array([0x68, 0x65, 0x6c, 0x6c, 0x6f]); // "hello"

const enc4 = encode(data);          // 2x size
const dec4 = decode(enc4);          // original

const enc64 = encode64(data);       // (blocks + 1) * 9 bytes
const dec64 = decode64(enc64);      // original

const raw = encode64Raw(data);      // blocks * 9 bytes, no length word
const rawDec = decode64Raw(raw);    // padded to multiple of 8
```

Single codeword helpers:

```js
import { ECC4_ENCODE, decode4, encode64Value, decode64Value } from 'ecc-secded';

const code = ECC4_ENCODE[0x5];      // 0x2d
const r = decode4(code ^ 0x08);     // { data: 5, corrected: true, pos: 4 }

const v = encode64Value(0x0123456789ABCDEFn);
const got = decode64Value(v);       // same BigInt
```

## File header

Encode output can start with a 6-byte header: the magic `ECCF`, version 1, and
the mode byte (`4`, `6` for 64-bit, or `R` for 64-bit raw):

```js
import { addHeader, readHeader } from 'ecc-secded';

const wrapped = addHeader('64', encode64(data));
const info = readHeader(wrapped);
info.mode;    // '64'
info.version; // 1
info.data;    // the encoded payload after the header
```

`readHeader` returns `null` when the input has no header. A wrong version or
mode byte throws. The header is not covered by ECC. The `ecc-secded` encode
commands add the header by default; use `--raw` for the legacy raw format.
Decode, check, and repair commands read the header and use its mode.

## Correction details

Use `decodeWithStats`, `decode64WithStats`, or `decode64RawWithStats` to get
the decoded bytes, the number of corrected bits, and the codeword positions:

```js
import { decodeWithStats } from 'ecc-secded';

const result = decodeWithStats(damagedBytes);
result.data;        // corrected bytes
result.stats;       // { bytes, correctedBits, uncorrectable }
result.corrections; // [{ codeword, bit }, ...]
```

For 4-bit mode, codeword `2*i` is the low nibble of output byte `i` and
codeword `2*i+1` is the high nibble. For 64-bit buffer mode, the length word
has codeword index `blocks`. For raw mode, the index is the block number.

## Command-line tool

The package installs an `ecc-secded` command:

```sh
npm install -g ecc-secded
printf 'hello' | ecc-secded encode - - | ecc-secded decode - -
ecc-secded encode64 input.bin output.e64
ecc-secded encode --raw input.bin output.raw
ecc-secded decode64 output.e64 restored.bin
ecc-secded check64 output.e64
ecc-secded repair64 damaged.e64 fixed.e64
ecc-secded encode64raw input.bin output.raw
ecc-secded decode64raw output.raw restored.raw
ecc-secded --help
```

Use `-` for stdin or stdout. If input or output is omitted, `-` is used.
Decode, check, and repair commands print a summary to stderr, including the
corrected bit positions. Repair commands write a valid encoded copy and do
not write output on an uncorrectable error.

Options:

- `--mode <4|64|64raw|auto>` overrides the command mode. `auto` detects the
  mode for decode, check, and repair commands. 64-bit files use the length
  word; 4-bit and raw 64-bit files can share an even length, so raw data is
  preferred only when its last block has zero padding.
- `--json` prints a JSON summary to stdout with `command`, `mode`, `detected`,
  `bytes`, `correctedBits`, `corrections`, `payloadBlocks`, and `output`.
  The output must be a file, not stdout.

```sh
ecc-secded decode --mode auto --json input.ecc output.bin
```

## Errors

`decode`, `decode64`, `decode64Raw`, and the `*WithStats` decode functions
throw `Error` on bad length or an uncorrectable (double-bit) error.
`decode4` and `decode64Value` return `null` for an uncorrectable codeword.
`decode64Value` throws `Error` when the input is not 9 bytes.

## Browser

`ecc.js` is an ES module with no Node-only APIs. Import it directly in the
browser:

```html
<script type="module">
  import { encode, decode } from './ecc.js';
</script>
```

## License

MIT. See the main repository for the full specification.
