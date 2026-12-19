import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import vm from 'node:vm';
import {
  correctionSummary, createStreamJob, decodeMode, detectMode, encodeMode,
  formatCorrections, initWasm, modeLabel, runJob, addHeader, readHeader,
} from './codec-jobs.js';
import { wasmReady } from './wasm-codec.js';

const site = dirname(fileURLToPath(import.meta.url));
const origin = 'https://example.test';

// Shared codec jobs (used by the page and the Web Worker).
const text = new TextEncoder().encode('hello world');
for (const mode of ['4', '64', '64raw']) {
  const encoded = runJob({ mode, action: 'encode', bytes: text });
  const decoded = runJob({ mode, action: 'decode', bytes: encoded.data });
  assert.equal(modeLabel(mode), mode === '64' ? '64-bit' : mode === '64raw' ? '64-bit raw' : '4-bit');
  assert.equal(decoded.stats.correctedBits, 0);
  if (mode === '64raw') {
    assert.equal(decoded.data.length, Math.ceil(text.length / 8) * 8);
    assert.deepEqual(Array.from(decoded.data.subarray(0, text.length)), Array.from(text));
  } else {
    assert.deepEqual(Array.from(decoded.data), Array.from(text));
  }
}
assert.throws(() => runJob({ mode: 'bad', action: 'encode', bytes: text }), /unknown mode/);
assert.throws(() => runJob({ mode: '4', action: 'bad', bytes: text }), /unknown action/);

const broken4 = encodeMode('4', new Uint8Array([5]));
broken4[0] ^= 0x08;
const fixed4 = decodeMode('4', broken4);
assert.equal(fixed4.stats.correctedBits, 1);
assert.equal(formatCorrections('4', fixed4.corrections, fixed4.payloadBlocks), ' (byte 0 low position 4)');
assert.equal(correctionSummary('4', fixed4), '1 corrected bit (byte 0 low position 4)');

const broken64 = encodeMode('64', text);
broken64[0] ^= 0x10;
const fixed64 = decodeMode('64', broken64);
assert.equal(fixed64.stats.correctedBits, 1);
assert.equal(formatCorrections('64', fixed64.corrections, fixed64.payloadBlocks), ' (block 0 position 5)');

// Streaming jobs must match the one-shot jobs for every chunk split.
function runStream(mode, action, input, sizes, header = false) {
  const job = createStreamJob(mode, action, header);
  const parts = [];
  const corrections = [];
  let offset = 0;
  let index = 0;
  while (offset < input.length) {
    const size = sizes[index % sizes.length];
    index++;
    const end = Math.min(offset + size, input.length);
    const out = job.push(input.subarray(offset, end));
    if (out.data.length) parts.push(out.data);
    corrections.push(...out.corrections);
    offset = end;
  }
  const done = job.finish();
  if (done.data.length) parts.push(done.data);
  corrections.push(...done.corrections);
  const total = parts.reduce((sum, part) => sum + part.length, 0);
  const data = new Uint8Array(total);
  let pos = 0;
  for (const part of parts) { data.set(part, pos); pos += part.length; }
  return { data, corrections, summary: job.summary() };
}

const payload = new Uint8Array(300);
for (let i = 0; i < payload.length; i++) payload[i] = (i * 37 + 11) & 0xff;
for (const mode of ['4', '64', '64raw']) {
  const expected = runJob({ mode, action: 'encode', bytes: payload }).data;
  const streamed = runStream(mode, 'encode', payload, [1, 7, 13, 64, 257]);
  assert.deepEqual(Array.from(streamed.data), Array.from(expected), `stream encode ${mode}`);
  assert.equal(streamed.summary.stats.bytes, expected.length);
  const decoded = runStream(mode, 'decode', expected, [2, 5, 9, 17, 100]);
  if (mode === '64raw') {
    assert.deepEqual(Array.from(decoded.data.subarray(0, payload.length)), Array.from(payload));
  } else {
    assert.deepEqual(Array.from(decoded.data), Array.from(payload));
  }
  assert.equal(decoded.summary.stats.bytes, decoded.data.length);
}

// Streamed decode reports the same corrected positions as one-shot decode.
const streamBroken = encodeMode('64', text);
streamBroken[0] ^= 0x10;
const streamFixed = runStream('64', 'decode', streamBroken, [9, 9, 9]);
assert.equal(streamFixed.summary.stats.correctedBits, 1);
assert.deepEqual(streamFixed.corrections, [{ codeword: 0, bit: 5 }]);
assert.equal(formatCorrections('64', streamFixed.corrections, streamFixed.summary.payloadBlocks), ' (block 0 position 5)');

// Bad lengths are rejected by streaming decode.
assert.throws(() => {
  const job = createStreamJob('4', 'decode');
  job.push(new Uint8Array([1]));
  job.finish();
}, /bad length/);
assert.throws(() => {
  const job = createStreamJob('64', 'decode');
  job.push(encodeMode('64raw', new Uint8Array([1, 0, 0, 0, 0, 0, 0, 0])));
  job.finish();
}, /bad length/);

// Multi-chunk 4-bit decode reports codeword positions in the full output.
{
  const chunked = encodeMode('4', new Uint8Array([1, 2, 3]));
  chunked[4] ^= 0x01; // third byte, low nibble codeword 4, bit 1
  const fixedChunked = runStream('4', 'decode', chunked, [2]);
  assert.deepEqual(fixedChunked.corrections, [{ codeword: 4, bit: 1 }]);
  assert.equal(formatCorrections('4', fixedChunked.corrections, 0), ' (byte 2 low position 1)');
}

// WebAssembly fast path: same results as pure JavaScript.
assert.equal(wasmReady(), false);
assert.equal(await initWasm(), true);
assert.equal(wasmReady(), true);
{
  const samples = [new Uint8Array(0), new Uint8Array([0]), text, payload, new Uint8Array(4097)];
  samples[4].forEach((_, i) => { samples[4][i] = (i * 91 + 3) & 0xff; });
  for (const sample of samples) {
    for (const mode of ['4', '64', '64raw']) {
      const fastEnc = runJob({ mode, action: 'encode', bytes: sample });
      const jsEnc = encodeMode(mode, sample);
      assert.deepEqual(Array.from(fastEnc.data), Array.from(jsEnc), `wasm encode ${mode}`);
      const fastDec = runJob({ mode, action: 'decode', bytes: fastEnc.data });
      const jsDec = decodeMode(mode, fastEnc.data);
      assert.deepEqual(Array.from(fastDec.data), Array.from(jsDec.data), `wasm decode ${mode}`);
      assert.deepEqual(fastDec.stats, jsDec.stats, `wasm stats ${mode}`);
      const streamed = runStream(mode, 'decode', fastEnc.data, [1, 5, 9, 64, 1000]);
      assert.deepEqual(Array.from(streamed.data), Array.from(jsDec.data), `wasm stream ${mode}`);
      assert.equal(streamed.summary.stats.bytes, jsDec.stats.bytes, `wasm stream bytes ${mode}`);
    }
  }
  // Damaged input falls back to JavaScript and keeps correction positions.
  const damaged = encodeMode('64', payload);
  damaged[0] ^= 0x10;
  damaged[damaged.length - 9] ^= 0x01;
  const repaired = runJob({ mode: '64', action: 'decode', bytes: damaged });
  assert.deepEqual(Array.from(repaired.data), Array.from(payload));
  assert.equal(repaired.stats.correctedBits, 2);
  assert.deepEqual(repaired.corrections, [{ codeword: 38, bit: 1 }, { codeword: 0, bit: 5 }]);
  const streamDamaged = runStream('64', 'decode', damaged, [17, 100]);
  assert.deepEqual(Array.from(streamDamaged.data), Array.from(payload));
  assert.equal(streamDamaged.summary.stats.correctedBits, 2);
  assert.deepEqual(streamDamaged.corrections, [{ codeword: 0, bit: 5 }, { codeword: 38, bit: 1 }]);
  // Bad lengths and uncorrectable input keep the JavaScript errors.
  assert.throws(() => runJob({ mode: '64', action: 'decode', bytes: new Uint8Array(10) }), /bad length/);
  assert.throws(() => runJob({ mode: '4', action: 'decode', bytes: new Uint8Array([1]) }), /bad length/);
  const doubleBad = encodeMode('4', new Uint8Array([5]));
  doubleBad[0] ^= 0x03;
  assert.throws(() => runJob({ mode: '4', action: 'decode', bytes: doubleBad }), /uncorrectable/);
  assert.equal(detectMode(encodeMode('64', text)).mode, '64');
}

// Mode detection.
assert.equal(detectMode(encodeMode('64', text)).mode, '64');
assert.equal(detectMode(encodeMode('4', text)).mode, '4');
assert.equal(detectMode(encodeMode('64raw', new Uint8Array([1, 2, 3]))).mode, '64raw');
assert.throws(() => detectMode(new Uint8Array([1])), /cannot detect mode/);

// File header: encode with header, decode with a different selected mode.
for (const mode of ['4', '64', '64raw']) {
  const wrapped = runJob({ mode, action: 'encode', bytes: text, header: true });
  const header = readHeader(wrapped.data);
  assert.ok(header !== null, `header present ${mode}`);
  assert.equal(header.mode, mode, `header mode ${mode}`);
  assert.deepEqual(Array.from(wrapped.data.subarray(0, 4)), [0x45, 0x43, 0x43, 0x46]);
  const payloadLen = mode === '4' ? text.length * 2 : (mode === '64' ? Math.ceil(text.length / 8) + 1 : Math.ceil(text.length / 8)) * 9;
  assert.equal(wrapped.data.length, payloadLen + 10);
  const wrongMode = mode === '4' ? '64' : '4';
  const decoded = runJob({ mode: wrongMode, action: 'decode', bytes: wrapped.data });
  assert.equal(decoded.mode, mode, `decode uses header mode ${mode}`);
  assert.equal(decoded.header, true);
  const expectedLength = mode === '64raw' ? Math.ceil(text.length / 8) * 8 : text.length;
  assert.deepEqual(Array.from(decoded.data.subarray(0, text.length)), Array.from(text));
  assert.equal(decoded.stats.bytes, expectedLength);
  assert.equal(detectMode(wrapped.data).mode, mode, `detect header ${mode}`);
  // Header must work in the stream path with tiny chunks too.
  const streamed = runStream(mode, 'decode', wrapped.data, [1, 2, 3, 5, 7]);
  assert.deepEqual(Array.from(streamed.data), Array.from(decoded.data), `stream decode header ${mode}`);
  assert.equal(streamed.summary.mode, mode, `stream header mode ${mode}`);
  assert.equal(streamed.summary.header, true, `stream header flag ${mode}`);
  const streamEnc = runStream(mode, 'encode', text, [1, 7, 13], true);
  assert.deepEqual(Array.from(streamEnc.data), Array.from(wrapped.data), `stream encode header ${mode}`);
  assert.equal(streamEnc.summary.mode, mode);
}
assert.throws(() => runJob({ mode: '4', action: 'decode', bytes: Uint8Array.from([0x45, 0x43, 0x43, 0x46, 0x09, 0x34, 0, 0]) }), /bad header version/);

// Manifest, icons, and page references.
const manifest = JSON.parse(readFileSync(join(site, 'manifest.webmanifest'), 'utf8'));
assert.equal(manifest.start_url, '/');
assert.equal(manifest.display, 'standalone');
assert.equal(manifest.icons.length, 2);
for (const icon of manifest.icons) {
  const path = join(site, icon.src);
  assert.ok(existsSync(path), `missing icon: ${icon.src}`);
  const png = readFileSync(path);
  assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
  const [w, h] = icon.sizes.split('x').map(Number);
  assert.equal(png.readUInt32BE(16), w);
  assert.equal(png.readUInt32BE(20), h);
  assert.match(icon.purpose, /maskable/);
}

const html = readFileSync(join(site, 'index.html'), 'utf8');
assert.ok(html.includes('rel="manifest"'));
assert.ok(html.includes('icon-192.png'));
assert.ok(html.includes('Content-Security-Policy'));
assert.ok(html.includes("'wasm-unsafe-eval'"), 'CSP allows WebAssembly');
assert.ok(existsSync(join(site, 'wasm', 'loader.js')), 'missing wasm loader');
for (let i = 0; i < 7; i++) {
  assert.ok(existsSync(join(site, 'wasm', 'chunks', `chunk-${i}.js`)), `missing wasm chunk ${i}`);
}
assert.ok(!/<script(?![^>]*\bsrc=)/i.test(html), 'inline script in index.html');
assert.ok(html.includes('id="compareBtn"'));
assert.ok(html.includes('id="compareBody"'));
for (const id of ['autoDetect', 'dropZone', 'fileProgress', 'cancelFile',
  'installBtn', 'updateNotice', 'reloadBtn', 'pasteText', 'copyOut', 'clearText']) {
  assert.ok(html.includes(`id="${id}"`), `missing control: ${id}`);
}
assert.ok(html.includes('aria-live="polite"'));

const app = readFileSync(join(site, 'app.js'), 'utf8');
assert.ok(app.includes('new Worker'));
assert.ok(app.includes('codec-worker.js'));
assert.ok(app.includes('correctionSummary'));
assert.ok(app.includes('compareBtn'));
assert.ok(app.includes("serviceWorker.register('/sw.js')"));
assert.ok(app.includes('runStreamFile'));
assert.ok(app.includes('result.parts'));
assert.ok(app.includes('detectMode'));
assert.ok(app.includes('beforeinstallprompt'));
assert.ok(app.includes('SKIP_WAITING'));
assert.ok(app.includes('initWasm'));
assert.ok(app.includes('wasmReady'));

const workerSource = readFileSync(join(site, 'codec-worker.js'), 'utf8');
assert.ok(workerSource.includes('runJob'));
assert.ok(workerSource.includes('createStreamJob'));
assert.ok(workerSource.includes('postMessage'));
assert.ok(workerSource.includes('initWasm'));
assert.ok(workerSource.includes("'chunk'"));
assert.ok(workerSource.includes("'finish'"));

// Service worker offline behavior in a small VM harness.
const swSource = readFileSync(join(site, 'sw.js'), 'utf8');
const listeners = {};
const cacheStore = new Map();
let offline = false;

function pathOf(request) {
  const raw = typeof request === 'string' ? request : request.url;
  return new URL(raw, origin).pathname;
}

function makeResponse(body) {
  return {
    ok: true,
    status: 200,
    body,
    clone() { return makeResponse(body); },
  };
}

function makeCache(name) {
  if (!cacheStore.has(name)) cacheStore.set(name, new Map());
  const store = cacheStore.get(name);
  return {
    async addAll(urls) {
      for (const url of urls) {
        const res = await fakeFetch(url);
        if (!res.ok) throw new Error(`cache add failed: ${url}`);
        store.set(pathOf(url), res);
      }
    },
    async put(request, response) {
      store.set(pathOf(request), response);
    },
    async match(request) {
      return store.get(pathOf(request));
    },
  };
}

async function fakeFetch(request) {
  if (offline) throw new Error('offline');
  const path = pathOf(request);
  if (path === '/new') return makeResponse('new page');
  const file = path === '/' ? 'index.html' : path.slice(1);
  const full = join(site, file);
  if (!existsSync(full)) return { ok: false, status: 404, body: 'missing', clone() { return this; } };
  return makeResponse(readFileSync(full, 'utf8'));
}

const caches = {
  async open(name) { return makeCache(name); },
  async keys() { return Array.from(cacheStore.keys()); },
  async delete(name) { return cacheStore.delete(name); },
  async match(request) {
    for (const store of cacheStore.values()) {
      if (store.has(pathOf(request))) return store.get(pathOf(request));
    }
    return undefined;
  },
};

const self = {
  location: new URL(`${origin}/sw.js`),
  addEventListener(type, fn) { listeners[type] = fn; },
  skipWaiting: async () => {},
  clients: { claim: async () => {} },
};

vm.runInNewContext(swSource, {
  self, caches, fetch: fakeFetch, URL, console,
});

assert.ok(listeners.install && listeners.activate && listeners.fetch);

let wait;
listeners.install({ waitUntil(p) { wait = p; } });
await wait;
const installed = cacheStore.get('ecc-v7');
assert.ok(installed, 'cache created on install');
const SW_ASSETS = ['/', '/index.html', '/styles.css', '/app.js', '/ecc.js',
  '/codec-jobs.js', '/codec-worker.js', '/wasm-codec.js', '/wasm/loader.js',
  ...Array.from({ length: 7 }, (_, i) => `/wasm/chunks/chunk-${i}.js`),
  '/manifest.webmanifest', '/icon-192.png', '/icon-512.png'];
for (const asset of SW_ASSETS) {
  assert.ok(installed.has(asset), `asset not cached: ${asset}`);
}

// Old caches are removed on activate.
cacheStore.set('ecc-v1', new Map());
listeners.activate({ waitUntil(p) { wait = p; } });
await wait;
assert.ok(!cacheStore.has('ecc-v1'), 'old cache removed');
assert.ok(cacheStore.has('ecc-v7'));

// The page can ask a waiting worker to take over.
assert.ok(listeners.message, 'message listener registered');
let skipped = false;
const originalSkip = self.skipWaiting;
self.skipWaiting = () => { skipped = true; };
listeners.message({ data: { type: 'SKIP_WAITING' } });
assert.ok(skipped, 'SKIP_WAITING calls skipWaiting');
self.skipWaiting = originalSkip;

async function dispatchFetch(request) {
  let responsePromise;
  listeners.fetch({
    request,
    respondWith(p) { responsePromise = p; },
  });
  return responsePromise;
}

// Offline navigation falls back to the cached app shell.
offline = true;
const offlineNav = await dispatchFetch({ method: 'GET', url: `${origin}/missing`, mode: 'navigate' });
assert.equal(offlineNav.body, readFileSync(join(site, 'index.html'), 'utf8'));

// Offline asset requests come from the cache.
const offlineAsset = await dispatchFetch({ method: 'GET', url: `${origin}/app.js`, mode: 'cors' });
assert.equal(offlineAsset.body, readFileSync(join(site, 'app.js'), 'utf8'));

// Online navigation is cached for later offline use.
offline = false;
const onlineNav = await dispatchFetch({ method: 'GET', url: `${origin}/new`, mode: 'navigate' });
assert.equal(onlineNav.body, 'new page');
await new Promise((resolve) => setTimeout(resolve, 0));
assert.ok(installed.has('/new'), 'online navigation cached');

// Non-GET requests are left to the browser.
const post = await dispatchFetch({ method: 'POST', url: `${origin}/api`, mode: 'cors' });
assert.equal(post, undefined);

console.log('PASS: web codec jobs, PWA manifest/icons, and offline service worker');
