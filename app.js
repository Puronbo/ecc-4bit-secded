import { ECC4_ENCODE, decode4, decode64RawWithStats } from './ecc.js';
import {
  correctionSummary, decodeMode, detectMode, encodeMode, formatCorrections,
  initWasm, modeLabel, readHeader, runJob, wasmReady,
} from './codec-jobs.js';

const codecReady = initWasm();

const $ = (id) => document.getElementById(id);
const WORKER_THRESHOLD = 256 * 1024;
const CHUNK_SIZE = 1024 * 1024;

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
function useHeader() { return $('useHeader').checked; }

function setStatus(id, msg, ok = true) {
  const el = $(id);
  el.textContent = msg;
  el.className = 'status ' + (ok ? 'ok' : 'err');
}

let worker = null;
let nextJobId = 1;
let nextStreamId = 1;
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

function workerCall(message, transfer) {
  return new Promise((resolve, reject) => {
    const w = getWorker();
    if (!w) { reject(new Error('worker unavailable')); return; }
    const id = nextJobId++;
    pending.set(id, { resolve, reject });
    w.postMessage({ id, ...message }, transfer || []);
  });
}

function runInWorker(m, action, bytes, header) {
  return workerCall({ mode: m, action, bytes, header }, [bytes.buffer]);
}

async function run(m, action, bytes, header = false) {
  await codecReady;
  if (bytes.length >= WORKER_THRESHOLD && typeof Worker !== 'undefined') {
    return runInWorker(m, action, bytes, header);
  }
  return runJob({ mode: m, action, bytes, header });
}

async function runStreamFile(m, action, file, onProgress, isCancelled, header = false) {
  const streamId = nextStreamId++;
  await workerCall({ type: 'start', streamId, mode: m, action, header });
  const parts = [];
  const corrections = [];
  let offset = 0;
  try {
    while (offset < file.size) {
      if (isCancelled()) throw new Error('cancelled');
      const end = Math.min(offset + CHUNK_SIZE, file.size);
      const chunk = new Uint8Array(await file.slice(offset, end).arrayBuffer());
      const res = await workerCall({ type: 'chunk', streamId, bytes: chunk }, [chunk.buffer]);
      if (res.data && res.data.length) parts.push(res.data);
      if (res.corrections && res.corrections.length) corrections.push(...res.corrections);
      offset = end;
      onProgress(offset / file.size);
    }
    const done = await workerCall({ type: 'finish', streamId });
    if (done.data && done.data.length) parts.push(done.data);
    if (done.corrections && done.corrections.length) corrections.push(...done.corrections);
    return { ...done.summary, corrections, parts };
  } catch (err) {
    try { await workerCall({ type: 'abort', streamId }); } catch (e) { /* ignore */ }
    throw err;
  }
}

async function detectFileHeader(file) {
  const head = new Uint8Array(await file.slice(0, 6).arrayBuffer());
  return readHeader(head);
}

async function detectFileMode(file) {
  const size = file.size;
  if (size === 0) return '4';
  if (size % 9 === 0) {
    const tail = new Uint8Array(await file.slice(size - 9).arrayBuffer());
    try {
      const info = decode64RawWithStats(tail);
      let length = 0n;
      for (let i = 7; i >= 0; i--) length = (length << 8n) | BigInt(info.data[i]);
      const blocks = size / 9 - 1;
      if (blocks === 0
        ? length === 0n
        : (length <= BigInt(blocks * 8) && length > BigInt((blocks - 1) * 8))) {
        return '64';
      }
    } catch (err) { /* not 64-bit */ }
    try {
      const info = decode64RawWithStats(tail);
      if (info.data[7] === 0) return '64raw';
    } catch (err) { /* not raw 64-bit */ }
  }
  if (size % 2 === 0) return '4';
  throw new Error('cannot detect mode');
}

function autoDetect() { return $('autoDetect').checked; }

$('encText').addEventListener('click', async () => {
  try {
    const m = mode();
    const input = toBytes($('textIn').value);
    const result = await run(m, 'encode', input, useHeader());
    $('textOut').value = toHex(result.data);
    setStatus('textStatus', `Encoded ${input.length} -> ${result.data.length} bytes (${modeLabel(m)}).`);
  } catch (e) { setStatus('textStatus', e.message, false); }
});

$('decText').addEventListener('click', async () => {
  try {
    let m = mode();
    const input = fromHex($('textOut').value || $('textIn').value);
    let detected = '';
    const header = readHeader(input);
    if (header !== null) {
      m = header.mode;
      detected = `Detected ${modeLabel(m)} header. `;
    } else if (autoDetect()) {
      const guess = detectMode(input);
      m = guess.mode;
      detected = `Detected ${modeLabel(m)}${guess.candidates.length > 1 ? ` (also valid: ${guess.candidates.slice(1).map(modeLabel).join(', ')})` : ''}. `;
    }
    const result = await run(m, 'decode', input);
    $('textOut').value = fromBytes(result.data);
    setStatus('textStatus',
      `${detected}Decoded ${input.length} -> ${result.stats.bytes} bytes (${modeLabel(m)}), ${correctionSummary(m, result)}.`);
  } catch (e) { setStatus('textStatus', e.message, false); }
});

$('pasteText').addEventListener('click', async () => {
  try {
    $('textIn').value = await navigator.clipboard.readText();
    setStatus('textStatus', 'Pasted from clipboard.');
  } catch (e) { setStatus('textStatus', `Paste failed: ${e.message}`, false); }
});

$('copyOut').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('textOut').value);
    setStatus('textStatus', 'Copied output.');
  } catch (e) { setStatus('textStatus', `Copy failed: ${e.message}`, false); }
});

$('clearText').addEventListener('click', () => {
  $('textIn').value = '';
  $('textOut').value = '';
  setStatus('textStatus', 'Cleared.');
});

let droppedFile = null;
const dropZone = $('dropZone');
const fileInput = $('fileIn');

function selectedFile() { return droppedFile || fileInput.files[0] || null; }

function showFileName() {
  const f = selectedFile();
  dropZone.textContent = f ? `Selected: ${f.name} (${f.size} bytes)` : 'Drop a file here or pick one below';
}

fileInput.addEventListener('change', () => { droppedFile = null; showFileName(); });
dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('over'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('over'));
dropZone.addEventListener('drop', (e) => {
  e.preventDefault();
  dropZone.classList.remove('over');
  const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
  if (f) { droppedFile = f; showFileName(); }
});

let activeJob = null;

function setFileBusy(busy) {
  $('encFile').disabled = busy;
  $('decFile').disabled = busy;
  $('cancelFile').hidden = !busy;
  if (!busy) {
    $('fileProgress').value = 0;
    activeJob = null;
  }
}

$('cancelFile').addEventListener('click', () => {
  if (activeJob) activeJob.cancelled = true;
});

async function processFile(action) {
  const f = selectedFile();
  if (!f) { setStatus('fileStatus', 'Pick a file first.', false); return; }
  const job = { cancelled: false };
  activeJob = job;
  setFileBusy(true);
  try {
    let m = mode();
    let detected = '';
    if (action === 'decode') {
      const header = await detectFileHeader(f);
      if (header !== null) {
        m = header.mode;
        detected = `Detected ${modeLabel(m)} header. `;
      } else if (autoDetect()) {
        m = await detectFileMode(f);
        detected = `Detected ${modeLabel(m)}. `;
      }
    }
    const progress = (ratio) => {
      $('fileProgress').value = Math.round(ratio * 100);
      setStatus('fileStatus', `${action === 'encode' ? 'Encoding' : 'Decoding'} ${f.name}: ${Math.round(ratio * 100)}%`);
    };
    let result;
    if (f.size >= WORKER_THRESHOLD && typeof Worker !== 'undefined') {
      result = await runStreamFile(m, action, f, progress, () => job.cancelled,
        action === 'encode' && useHeader());
    } else {
      const buf = new Uint8Array(await f.arrayBuffer());
      result = await run(m, action, buf, action === 'encode' && useHeader());
    }
    const parts = result.parts || (result.data && result.data.length ? [result.data] : []);
    const name = action === 'encode' ? `${f.name}.ecc` : (f.name.replace(/\.ecc$/, '') || 'decoded.bin');
    downloadParts(parts, name);
    if (action === 'encode') {
      setStatus('fileStatus', `Encoded ${f.size} -> ${result.stats.bytes} bytes (${modeLabel(m)}).`);
    } else {
      setStatus('fileStatus',
        `${detected}Decoded ${f.size} -> ${result.stats.bytes} bytes (${modeLabel(m)}), ${correctionSummary(m, result)}.`);
    }
  } catch (e) {
    setStatus('fileStatus', e.message === 'cancelled' ? 'Cancelled.' : e.message, e.message !== 'cancelled');
  } finally {
    setFileBusy(false);
  }
}

$('encFile').addEventListener('click', () => processFile('encode'));
$('decFile').addEventListener('click', () => processFile('decode'));

function downloadParts(parts, name) {
  const url = URL.createObjectURL(new Blob(parts));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

$('benchBtn').addEventListener('click', async () => {
  await codecReady;
  const size = 1024 * 1024;
  const data = new Uint8Array(size);
  for (let i = 0; i < size; i++) data[i] = i & 0xff;
  const t0 = performance.now();
  const jsEnc = encodeMode('64', data);
  const t1 = performance.now();
  const jsDec = decodeMode('64', jsEnc);
  const t2 = performance.now();
  const hasWasm = wasmReady();
  let wasmText = 'WebAssembly not available';
  let ok = eq(jsDec.data, data);
  if (hasWasm) {
    const t3 = performance.now();
    const wasmEnc = runJob({ mode: '64', action: 'encode', bytes: data });
    const t4 = performance.now();
    const wasmDec = runJob({ mode: '64', action: 'decode', bytes: wasmEnc.data });
    const t5 = performance.now();
    ok = ok && eq(wasmDec.data, data);
    wasmText = `WebAssembly: encode in ${(t4 - t3).toFixed(1)} ms, decode in ${(t5 - t4).toFixed(1)} ms`;
  }
  $('benchStatus').textContent = `Pure JS: encode in ${(t1 - t0).toFixed(1)} ms, decode in ${(t2 - t1).toFixed(1)} ms. ${wasmText}. ok=${ok}`;
  $('benchStatus').className = ok ? 'status ok' : 'status err';
});

function eq(a, b) {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

$('compareBtn').addEventListener('click', async () => {
  await codecReady;
  const size = 256 * 1024;
  const data = new Uint8Array(size);
  for (let i = 0; i < size; i++) data[i] = (i * 31 + 7) & 0xff;
  const rows = [];
  for (const m of ['4', '64', '64raw', '64rawlen']) {
    const t0 = performance.now();
    const enc = runJob({ mode: m, action: 'encode', bytes: data });
    const t1 = performance.now();
    const dec = runJob({ mode: m, action: 'decode', bytes: enc.data });
    const t2 = performance.now();
    const ok = (m === '64raw')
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

let deferredPrompt = null;
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredPrompt = e;
  $('installBtn').hidden = false;
});
$('installBtn').addEventListener('click', async () => {
  if (!deferredPrompt) return;
  deferredPrompt.prompt();
  await deferredPrompt.userChoice;
  deferredPrompt = null;
  $('installBtn').hidden = true;
});

if ('serviceWorker' in navigator) {
  const hadController = !!navigator.serviceWorker.controller;
  let reloading = false;
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (!hadController || reloading) return;
    reloading = true;
    window.location.reload();
  });
  window.addEventListener('load', async () => {
    try {
      const reg = await navigator.serviceWorker.register('/sw.js');
      const showUpdate = () => { $('updateNotice').hidden = false; };
      if (reg.waiting) showUpdate();
      reg.addEventListener('updatefound', () => {
        const installing = reg.installing;
        if (!installing) return;
        installing.addEventListener('statechange', () => {
          if (installing.state === 'installed' && navigator.serviceWorker.controller) showUpdate();
        });
      });
      $('reloadBtn').addEventListener('click', () => {
        if (reg.waiting) {
          reg.waiting.postMessage({ type: 'SKIP_WAITING' });
        } else {
          window.location.reload();
        }
      });
    } catch (err) { /* offline or blocked */ }
  });
}
