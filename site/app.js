import { ECC4_ENCODE, decode4 } from './ecc.js';
import {
  correctionSummary, formatCorrections, modeLabel, runJob,
} from './codec-jobs.js';

const $ = (id) => document.getElementById(id);
const WORKER_THRESHOLD = 256 * 1024;

function toBytes(s) { return new TextEncoder().encode(s); }
function fromBytes(b) { return new TextDecoder().decode(b); }
function toHex(b) { return Array.from(b).map((x) => x.toString(16).padStart(2, '0')).join(' '); }
function fromHex(s) {
  const trimmed = s.trim();
  if (!trimmed) return new Uint8Array(0);
  const parts = trimmed.split(/[\s,]+/).filter(Boolean);
  const out = new Uint8Array(parts.length);
  for (let i = 0; i < parts.length; i++) {
    if (!/^[0-9a-fA-F]{1,2}$/.test(parts[i])) throw new Error('invalid hex input');
    out[i] = parseInt(parts[i], 16);
  }
  return out;
}

function mode() { return $('mode').value; }

function setStatus(id, msg, ok = true) {
  const el = $(id);
  el.textContent = msg;
  el.className = 'status ' + (ok ? 'ok' : 'err');
}

let worker = null;
let nextJobId = 1;
const pending = new Map();

function getWorker() {
  if (!worker && typeof Worker !== 'undefined') {
    worker = new Worker(new URL('./codec-worker.js', import.meta.url), { type: 'module' });
    worker.onmessage = (event) => {
      const { id, ok, ...rest } = event.data;
      const job = pending.get(id);
      if (!job) return;
      pending.delete(id);
      if (ok) job.resolve(rest);
      else job.reject(new Error(rest.error));
    };
    worker.onerror = (event) => {
      for (const job of pending.values()) job.reject(new Error(event.message || 'worker error'));
      pending.clear();
      worker = null;
    };
  }
  return worker;
}

function runInWorker(m, action, bytes) {
  return new Promise((resolve, reject) => {
    const w = getWorker();
    if (!w) {
      try { resolve(runJob({ mode: m, action, bytes })); } catch (err) { reject(err); }
      return;
    }
    const id = nextJobId++;
    pending.set(id, { resolve, reject });
    w.postMessage({ id, mode: m, action, bytes }, [bytes.buffer]);
  });
}

async function run(m, action, bytes) {
  if (bytes.length >= WORKER_THRESHOLD && typeof Worker !== 'undefined') {
    return runInWorker(m, action, bytes);
  }
  return runJob({ mode: m, action, bytes });
}

$('encText').addEventListener('click', async () => {
  try {
    const m = mode();
    const input = toBytes($('textIn').value);
    const result = await run(m, 'encode', input);
    $('textOut').value = toHex(result.data);
    setStatus('textStatus', `Encoded ${input.length} -> ${result.data.length} bytes (${modeLabel(m)}).`);
  } catch (e) { setStatus('textStatus', e.message, false); }
});

$('decText').addEventListener('click', async () => {
  try {
    const m = mode();
    const input = fromHex($('textOut').value || $('textIn').value);
    const result = await run(m, 'decode', input);
    $('textOut').value = fromBytes(result.data);
    setStatus('textStatus',
      `Decoded ${input.length} -> ${result.stats.bytes} bytes (${modeLabel(m)}), ${correctionSummary(m, result)}.`);
  } catch (e) { setStatus('textStatus', e.message, false); }
});

$('encFile').addEventListener('click', async () => {
  const f = $('fileIn').files[0];
  if (!f) { setStatus('fileStatus', 'Pick a file first.', false); return; }
  try {
    const m = mode();
    const buf = new Uint8Array(await f.arrayBuffer());
    const inputLength = buf.length;
    const result = await run(m, 'encode', buf);
    download(result.data, f.name + '.ecc');
    setStatus('fileStatus', `Encoded ${inputLength} -> ${result.data.length} bytes (${modeLabel(m)}).`);
  } catch (e) { setStatus('fileStatus', e.message, false); }
});

$('decFile').addEventListener('click', async () => {
  const f = $('fileIn').files[0];
  if (!f) { setStatus('fileStatus', 'Pick a file first.', false); return; }
  try {
    const m = mode();
    const buf = new Uint8Array(await f.arrayBuffer());
    const inputLength = buf.length;
    const result = await run(m, 'decode', buf);
    download(result.data, f.name.replace(/\.ecc$/, '') || 'decoded.bin');
    setStatus('fileStatus',
      `Decoded ${inputLength} -> ${result.stats.bytes} bytes (${modeLabel(m)}), ${correctionSummary(m, result)}.`);
  } catch (e) { setStatus('fileStatus', e.message, false); }
});

function download(bytes, name) {
  const url = URL.createObjectURL(new Blob([bytes]));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

$('benchBtn').addEventListener('click', () => {
  const size = 1024 * 1024;
  const data = new Uint8Array(size);
  for (let i = 0; i < size; i++) data[i] = i & 0xff;
  const t0 = performance.now();
  const enc = runJob({ mode: '64', action: 'encode', bytes: data });
  const t1 = performance.now();
  const dec = runJob({ mode: '64', action: 'decode', bytes: enc.data });
  const t2 = performance.now();
  $('benchStatus').textContent = `encode ${(size / 1024 / 1024).toFixed(2)} MB in ${(t1 - t0).toFixed(1)} ms; decode in ${(t2 - t1).toFixed(1)} ms; ok=${eq(dec.data, data)}`;
  $('benchStatus').className = 'status ok';
});

function eq(a, b) {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

$('compareBtn').addEventListener('click', () => {
  const size = 256 * 1024;
  const data = new Uint8Array(size);
  for (let i = 0; i < size; i++) data[i] = (i * 31 + 7) & 0xff;
  const rows = [];
  for (const m of ['4', '64', '64raw']) {
    const t0 = performance.now();
    const enc = runJob({ mode: m, action: 'encode', bytes: data });
    const t1 = performance.now();
    const dec = runJob({ mode: m, action: 'decode', bytes: enc.data });
    const t2 = performance.now();
    const ok = m === '64raw'
      ? eq(dec.data.subarray(0, data.length), data)
      : eq(dec.data, data);
    rows.push({
      mode: m,
      encoded: enc.data.length,
      overhead: ((enc.data.length - size) / size) * 100,
      encMs: t1 - t0,
      decMs: t2 - t1,
      ok,
    });
  }
  const body = $('compareBody');
  body.replaceChildren();
  for (const row of rows) {
    const tr = document.createElement('tr');
    const cells = [
      modeLabel(row.mode),
      `${row.encoded} bytes`,
      `${row.overhead.toFixed(2)}%`,
      `${row.encMs.toFixed(1)} ms`,
      `${row.decMs.toFixed(1)} ms`,
      row.ok ? 'OK' : 'MISMATCH',
    ];
    for (const text of cells) {
      const td = document.createElement('td');
      td.textContent = text;
      tr.appendChild(td);
    }
    body.appendChild(tr);
  }
  setStatus('compareStatus', `Compared ${size / 1024} KiB across all modes.`);
});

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

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  });
}
