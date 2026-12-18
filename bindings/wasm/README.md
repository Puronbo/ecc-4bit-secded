# WebAssembly build

The WebAssembly build uses Emscripten. The generated `ecc.mjs` and `ecc.wasm`
files in this folder are build outputs and are not checked in. Build them
first with `sh tools/build_wasm.sh`. The script also packs the wasm binary into
`site/wasm/chunks` for the web demo, where those chunk files are committed.

## Usage

```sh
sh tools/build_wasm.sh
```

```js
import { encode, decode } from './bindings/wasm/index.mjs';

const data = new TextEncoder().encode('hello');
const encoded = await encode('64', data);
const result = await decode('64', encoded);
console.log(result.data, result.stats.correctedBits);
```

Modes are `'4'`, `'64'`, and `'64raw'`. `decode` returns `{ data, stats }`,
where `stats` has `bytes`, `correctedBits`, and `uncorrectable`. It throws
`uncorrectable` (with `badIndex`) for uncorrectable input.

## Rebuild

Install Emscripten, then run from the repository root:

```sh
sh tools/build_wasm.sh
node bindings/wasm/test_wasm.mjs
```

The build exports the 4-bit and 64-bit buffer encode/decode functions, the
stats variants, size helpers, and `malloc`/`free`. The wrapper in `index.mjs`
copies byte arrays into the WASM heap and frees them after each call.
