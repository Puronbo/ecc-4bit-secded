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

## Errors

`decode`, `decode64`, and `decode64Raw` throw `Error` on bad length or an
uncorrectable (double-bit) error. `decode4` and `decode64Value` return `null`
for an uncorrectable codeword.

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