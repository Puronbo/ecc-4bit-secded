import { encode, decode, encode64, decode64, encode64Raw, decode64Raw, ECC4_ENCODE, decode4 } from './ecc.js';

const $ = (id) => document.getElementById(id);

function toBytes(s) { return new TextEncoder().encode(s); }
function fromBytes(b) { return new TextDecoder().decode(b); }
function toHex(b) { return Array.from(b).map(x => x.toString(16).padStart(2, '0')).join(' '); }
function fromHex(s) {
  const parts = s.trim().split(/[\s,]+/).filter(Boolean);
  const out = new Uint8Array(parts.length);
  for (let i = 0; i < parts.length; i++) out[i] = parseInt(parts[i], 16);
  return out;
}

function mode() { return $('mode').value; }

function setStatus(id, msg, ok = true) {
  const el = $(id);
  el.textContent = msg;
  el.className = 'status ' + (ok ? 'ok' : 'err');
}

$('encText').addEventListener('click', () => {
  try {
    const b = toBytes($('textIn').value);
    let enc;
    if (mode() === '4') enc = encode(b);
    else if (mode() === '64') enc = encode64(b);
    else enc = encode64Raw(b);
    $('textOut').value = toHex(enc);
    setStatus('textStatus', `Encoded ${b.length} bytes -> ${enc.length} bytes.`);
  } catch (e) { setStatus('textStatus', e.message, false); }
});

$('decText').addEventListener('click', () => {
  try {
    const b = fromHex($('textOut').value || $('textIn').value);
    let dec;
    if (mode() === '4') dec = decode(b);
    else if (mode() === '64') dec = decode64(b);
    else dec = decode64Raw(b);
    $('textOut').value = fromBytes(dec);
    setStatus('textStatus', `Decoded ${b.length} bytes -> ${dec.length} bytes.`);
  } catch (e) { setStatus('textStatus', e.message, false); }
});

$('encFile').addEventListener('click', async () => {
  const f = $('fileIn').files[0];
  if (!f) { setStatus('fileStatus', 'Pick a file first.', false); return; }
  const buf = new Uint8Array(await f.arrayBuffer());
  let enc;
  if (mode() === '4') enc = encode(buf);
  else if (mode() === '64') enc = encode64(buf);
  else enc = encode64Raw(buf);
  download(enc, f.name + '.ecc');
  setStatus('fileStatus', `Encoded ${buf.length} -> ${enc.length} bytes.`);
});

$('decFile').addEventListener('click', async () => {
  const f = $('fileIn').files[0];
  if (!f) { setStatus('fileStatus', 'Pick a file first.', false); return; }
  const buf = new Uint8Array(await f.arrayBuffer());
  try {
    let dec;
    if (mode() === '4') dec = decode(buf);
    else if (mode() === '64') dec = decode64(buf);
    else dec = decode64Raw(buf);
    download(dec, f.name.replace(/\.ecc$/, '') || 'decoded.bin');
    setStatus('fileStatus', `Decoded ${buf.length} -> ${dec.length} bytes.`);
  } catch (e) { setStatus('fileStatus', e.message, false); }
});

function download(bytes, name) {
  const url = URL.createObjectURL(new Blob([bytes]));
  const a = document.createElement('a');
  a.href = url; a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

$('benchBtn').addEventListener('click', () => {
  const size = 1024 * 1024;
  const data = new Uint8Array(size);
  for (let i = 0; i < size; i++) data[i] = i & 0xff;
  const t0 = performance.now();
  const enc = encode64(data);
  const t1 = performance.now();
  const dec = decode64(enc);
  const t2 = performance.now();
  $('benchStatus').textContent = `encode ${(size/1024/1024).toFixed(2)} MB in ${(t1-t0).toFixed(1)} ms; decode in ${(t2-t1).toFixed(1)} ms; ok=${eq(dec,data)}`;
  $('benchStatus').className = 'ok';
});

function eq(a,b){ if(a.length!==b.length) return false; for(let i=0;i<a.length;i++) if(a[i]!==b[i]) return false; return true; }

$('flipBtn').addEventListener('click', () => {
  const d = Number($('nibble').value) & 0x0f;
  const bit = Number($('flipBit').value);
  const code = ECC4_ENCODE[d];
  const broken = code ^ (1 << bit);
  const r = decode4(broken);
  if (!r) { setStatus('flipStatus', 'Uncorrectable.', false); return; }
  const ok = r.data === d;
  setStatus('flipStatus', `code 0x${code.toString(16)} -> 0x${broken.toString(16)}; decoded ${r.data} (corrected=${r.corrected}, pos=${r.pos}) ${ok ? 'OK' : 'MISMATCH'}`, ok);
});