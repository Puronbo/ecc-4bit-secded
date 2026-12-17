import { encode, decode, encode64, decode64, encode64Raw, decode64Raw } from './ecc.js';

const $ = (id) => document.getElementById(id);
(async () => { try { const { mode } = await chrome.storage.sync.get('mode'); if (mode) $('mode').value = mode; } catch (e) {} })();
function toBytes(s) { return new TextEncoder().encode(s); }
function fromBytes(b) { return new TextDecoder().decode(b); }
function toHex(b) { return Array.from(b).map(x => x.toString(16).padStart(2, '0')).join(' '); }
function fromHex(s) {
  const parts = s.trim().split(/[\s,]+/).filter(Boolean);
  const out = new Uint8Array(parts.length);
  for (let i = 0; i < parts.length; i++) out[i] = parseInt(parts[i], 16);
  return out;
}
function run(fn) {
  try {
    const enc = fn(new TextEncoder().encode($('in').value));
    // encode path: input text -> encoded hex
    $('out').value = toHex(enc);
    $('status').textContent = `Encoded ${$('in').value.length} chars -> ${enc.length} bytes.`;
    $('status').className = 'ok';
  } catch (e) {
    $('status').textContent = e.message; $('status').className = 'err';
  }
}

function encMode(b) {
  const m = $('mode').value;
  if (m === '4') return encode(b);
  if (m === '64') return encode64(b);
  return encode64Raw(b);
}
function decMode(b) {
  const m = $('mode').value;
  if (m === '4') return decode(b);
  if (m === '64') return decode64(b);
  return decode64Raw(b);
}

$('enc').addEventListener('click', () => {
  try {
    const b = toBytes($('in').value);
    const enc = encMode(b);
    $('out').value = toHex(enc);
    $('status').textContent = `Encoded ${b.length} -> ${enc.length} bytes.`;
    $('status').className = 'ok';
  } catch (e) { $('status').textContent = e.message; $('status').className = 'err'; }
});
$('dec').addEventListener('click', () => {
  try {
    const b = fromHex($('in').value || $('out').value);
    const dec = decMode(b);
    $('out').value = fromBytes(dec);
    $('status').textContent = `Decoded ${b.length} -> ${dec.length} bytes.`;
    $('status').className = 'ok';
  } catch (e) { $('status').textContent = e.message; $('status').className = 'err'; }
});
$('copy').addEventListener('click', async () => {
  await navigator.clipboard.writeText($('out').value);
  $('status').textContent = 'Copied.'; $('status').className = 'ok';
});

$('encFile').addEventListener('click', async () => {
  const f = $('file').files[0];
  if (!f) { $('status').textContent = 'Pick a file.'; $('status').className='err'; return; }
  const buf = new Uint8Array(await f.arrayBuffer());
  const enc = encMode(buf);
  download(enc, f.name + '.ecc');
  $('status').textContent = `Encoded ${buf.length} -> ${enc.length} bytes.`; $('status').className='ok';
});
$('decFile').addEventListener('click', async () => {
  const f = $('file').files[0];
  if (!f) { $('status').textContent = 'Pick a file.'; $('status').className='err'; return; }
  const buf = new Uint8Array(await f.arrayBuffer());
  try {
    const dec = decMode(buf);
    download(dec, f.name.replace(/\.ecc$/, '') || 'decoded.bin');
    $('status').textContent = `Decoded ${buf.length} -> ${dec.length} bytes.`; $('status').className='ok';
  } catch (e) { $('status').textContent = e.message; $('status').className='err'; }
});
function download(bytes, name) {
  const url = URL.createObjectURL(new Blob([bytes]));
  const a = document.createElement('a');
  a.href = url; a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}