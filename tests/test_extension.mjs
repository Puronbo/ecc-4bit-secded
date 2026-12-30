import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import {
  correctionSummary, decodeMode, detectMode, encodeMode, formatCorrections,
  encodeWithHeader, fromHex, modeLabel, normalizeMode, readHeader, repairMode, toHex,
} from '../extensions/browser/codec-utils.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const ext = join(root, 'extensions', 'browser');
const manifest = JSON.parse(readFileSync(join(ext, 'manifest.json'), 'utf8'));
const firefox = JSON.parse(readFileSync(join(ext, 'manifest.firefox.json'), 'utf8'));

assert.equal(manifest.manifest_version, 3);
assert.deepEqual(manifest.permissions, ['contextMenus', 'storage']);
assert.equal(manifest.minimum_chrome_version, '102');
assert.match(manifest.content_security_policy.extension_pages, /script-src 'self'/);
assert.match(manifest.content_security_policy.extension_pages, /object-src 'self'/);
assert.equal(manifest.background.type, 'module');
assert.ok(manifest.commands._execute_action);
assert.ok(manifest.commands['open-demo']);
assert.equal(manifest.options_page, 'options.html');
assert.equal(manifest.action.default_popup, 'popup.html');

// Firefox manifest: event page, add-on ID, same permissions and CSP.
assert.equal(firefox.manifest_version, 3);
assert.deepEqual(firefox.permissions, ['contextMenus', 'storage']);
assert.deepEqual(firefox.background.scripts, ['background.js']);
assert.equal(firefox.background.type, 'module');
assert.equal(firefox.options_ui.page, 'options.html');
assert.equal(firefox.action.default_popup, 'popup.html');
assert.ok(firefox.browser_specific_settings.gecko.id);
assert.ok(firefox.browser_specific_settings.gecko.strict_min_version);
assert.match(firefox.content_security_policy.extension_pages, /script-src 'self'/);
assert.equal(firefox.minimum_chrome_version, undefined);

const referenced = [
  manifest.background.service_worker,
  manifest.options_page,
  manifest.action.default_popup,
  ...Object.values(manifest.icons),
  ...Object.values(manifest.action.default_icon),
  'result.html',
  'ecc.js',
  'codec-utils.js',
  'worker.js',
  'manifest.firefox.json',
  'STORE.md',
];
for (const path of referenced) {
  assert.ok(existsSync(join(ext, path)), `missing extension file: ${path}`);
}

for (const [size, path] of Object.entries(manifest.icons)) {
  const png = readFileSync(join(ext, path));
  assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
  assert.equal(png.readUInt32BE(16), Number(size));
  assert.equal(png.readUInt32BE(20), Number(size));
}

for (const page of ['popup.html', 'options.html', 'result.html']) {
  const html = readFileSync(join(ext, page), 'utf8');
  assert.ok(!/<script(?![^>]*\bsrc=)/i.test(html), `inline script in ${page}`);
  assert.ok(html.includes('https://ecc-web-demo-u98wjf.freebuff.site'), `demo link in ${page}`);
  assert.ok(html.includes('rel="noopener noreferrer"'), `noopener link in ${page}`);
  assert.ok(html.includes('Nothing is uploaded'), `privacy note in ${page}`);
}

const popupHtml = readFileSync(join(ext, 'popup.html'), 'utf8');
for (const id of ['check', 'repair', 'checkFile', 'repairFile', 'autoDetect']) {
  assert.ok(popupHtml.includes(`id="${id}"`), `missing popup control: ${id}`);
}
assert.ok(popupHtml.includes('aria-live="polite"'));

for (const script of ['background.js', 'popup.js', 'options.js', 'result.js', 'codec-utils.js', 'worker.js']) {
  const source = readFileSync(join(ext, script), 'utf8');
  assert.ok(!/\binnerHTML\b/.test(source), `innerHTML in ${script}`);
  assert.ok(!/\beval\s*\(/.test(source), `eval in ${script}`);
  assert.ok(!/new\s+Function\b/.test(source), `Function constructor in ${script}`);
  assert.ok(!/document\.write\b/.test(source), `document.write in ${script}`);
}

for (const script of ['background.js', 'popup.js', 'options.js', 'result.js']) {
  const source = readFileSync(join(ext, script), 'utf8');
  assert.ok(source.includes('globalThis.browser ?? globalThis.chrome'), `api shim in ${script}`);
  assert.ok(!/\bchrome\./.test(source), `unshimmed chrome API in ${script}`);
}

const background = readFileSync(join(ext, 'background.js'), 'utf8');
assert.ok(background.includes("storage.sync.get('mode')"));
assert.ok(background.includes('normalizeMode'));
assert.ok(background.includes('MAX_SELECTION_BYTES'));
assert.ok(background.includes('open-demo'));
for (const action of ['ecc-encode', 'ecc-decode', 'ecc-check', 'ecc-repair']) {
  assert.ok(background.includes(action), `missing context menu item: ${action}`);
}
assert.ok(background.includes('autoDetect'));

const popup = readFileSync(join(ext, 'popup.js'), 'utf8');
assert.ok(popup.includes('new Worker'));
assert.ok(popup.includes('worker.js'));
assert.ok(popup.includes("runText('check')"));
assert.ok(popup.includes("runFile('repair')"));

const result = readFileSync(join(ext, 'result.js'), 'utf8');
assert.ok(result.includes('decodeMode'));
assert.ok(result.includes('repairMode'));
assert.ok(result.includes('detectMode'));
assert.ok(result.includes('correctionSummary'));

const worker = readFileSync(join(ext, 'worker.js'), 'utf8');
assert.ok(worker.includes('decodeMode'));
assert.ok(worker.includes('repairMode'));
assert.ok(worker.includes('detectMode'));
assert.ok(worker.includes('postMessage'));

const store = readFileSync(join(ext, 'STORE.md'), 'utf8');
assert.ok(store.includes('does not collect'));
assert.ok(store.includes('ecc-extension-chrome.zip'));
assert.ok(store.includes('ecc-extension-firefox.zip'));

// Shared codec helpers work in Node as well as in extension pages.
assert.equal(normalizeMode('64'), '64');
assert.equal(normalizeMode('64raw'), '64raw');
assert.equal(normalizeMode('bad'), '4');
assert.equal(modeLabel('64raw'), '64-bit raw');
assert.deepEqual(Array.from(fromHex('68 65,6c')), [0x68, 0x65, 0x6c]);
assert.throws(() => fromHex('zz'), /invalid hex/);
assert.throws(() => fromHex('123'), /invalid hex/);

const data = new TextEncoder().encode('hello');
for (const mode of ['4', '64', '64raw']) {
  const encoded = encodeMode(mode, data);
  const decoded = decodeMode(mode, encoded);
  assert.equal(toHex(decoded.data), toHex(mode === '64raw' ? new Uint8Array([...data, 0, 0, 0]) : data));
  assert.equal(decoded.stats.correctedBits, 0);
  assert.equal(detectMode(encoded).mode, mode, `detect ${mode}`);
}

const broken = encodeMode('4', new Uint8Array([5]));
broken[0] ^= 0x08;
const repaired = decodeMode('4', broken);
assert.equal(repaired.stats.correctedBits, 1);
assert.equal(formatCorrections('4', repaired.corrections, 0), ' (byte 0 low position 4)');
assert.equal(correctionSummary('4', repaired), '1 corrected bit (byte 0 low position 4)');
assert.deepEqual(Array.from(repairMode('4', broken).data), [0x2d, 0x00]);

const hello64 = encodeMode('64', data);
hello64[0] ^= 0x10;
const repaired64 = decodeMode('64', hello64);
assert.equal(repaired64.stats.correctedBits, 1);
assert.equal(formatCorrections('64', repaired64.corrections, repaired64.payloadBlocks),
  ' (block 0 position 5)');
assert.deepEqual(Array.from(repairMode('64', hello64).data), Array.from(encodeMode('64', data)));

// File header: encoded files carry the mode; decoders use it.
for (const mode of ['4', '64', '64raw']) {
  const wrapped = encodeWithHeader(mode, data);
  const header = readHeader(wrapped);
  assert.equal(header.mode, mode, `header mode ${mode}`);
  const decoded = decodeMode('64', wrapped);
  const expected = mode === '64raw' ? new Uint8Array([...data, 0, 0, 0]) : data;
  assert.equal(toHex(decoded.data), toHex(expected), `header decode ${mode}`);
  assert.equal(detectMode(wrapped).mode, mode, `header detect ${mode}`);
  const repaired = repairMode(mode, wrapped);
  assert.equal(toHex(repaired.data), toHex(wrapped), `header repair ${mode}`);
  assert.equal(repaired.header, true);
}
assert.throws(() => readHeader(Uint8Array.from([0x45, 0x43, 0x43, 0x46, 0x09, 0x34])), /bad header version/);

console.log('PASS: extension manifest, security, and codec helpers');
