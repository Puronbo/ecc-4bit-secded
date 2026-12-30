import {
  correctionSummary, fromHex, modeLabel, normalizeMode, toHex,
} from './codec-utils.js';

const api = globalThis.browser ?? globalThis.chrome;
const MAX_FILE_BYTES = 64 * 1024 * 1024;
const $ = (id) => document.getElementById(id);

function setStatus(message, ok = true) {
  $('status').textContent = message;
  $('status').className = ok ? 'ok' : 'err';
}

function currentMode() {
  return normalizeMode($('mode').value);
}

function actionMode(action) {
  if (action !== 'encode' && $('autoDetect').checked) return 'auto';
  return currentMode();
}

let worker = null;
let nextId = 1;
const pending = new Map();

function getWorker() {
  if (!worker) {
    worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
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

function runWorker(action, mode, bytes) {
  return new Promise((resolve, reject) => {
    const w = getWorker();
    const id = nextId++;
    pending.set(id, { resolve, reject });
    w.postMessage({ id, action, mode, bytes }, [bytes.buffer]);
  });
}

function summaryText(action, result) {
  const label = modeLabel(result.mode);
  const detected = result.detected ? ' (detected)' : '';
  const positions = correctionSummary(result.mode, result);
  if (action === 'encode') return `Encoded ${result.stats.bytes} bytes (${label}).`;
  if (action === 'check') return `Checked ${result.stats.bytes} bytes (${label}${detected}), ${positions}.`;
  if (action === 'repair') return `Repaired ${result.stats.bytes} bytes (${label}${detected}), ${positions}.`;
  return `Decoded ${result.stats.bytes} bytes (${label}${detected}), ${positions}.`;
}

(async () => {
  try {
    const { mode } = await api.storage.sync.get('mode');
    $('mode').value = normalizeMode(mode);
  } catch (err) {
    // Keep the default 4-bit mode if storage is unavailable.
  }
})();

async function runText(action) {
  try {
    const mode = actionMode(action);
    const input = action === 'encode'
      ? new TextEncoder().encode($('in').value)
      : fromHex($('in').value || $('out').value);
    const result = await runWorker(action, mode, input);
    if (action === 'encode' || action === 'repair') {
      $('out').value = toHex(result.data);
    } else if (action === 'decode') {
      $('out').value = new TextDecoder().decode(result.data);
    }
    setStatus(summaryText(action, result));
  } catch (err) {
    setStatus(err.message, false);
  }
}

$('enc').addEventListener('click', () => runText('encode'));
$('dec').addEventListener('click', () => runText('decode'));
$('check').addEventListener('click', () => runText('check'));
$('repair').addEventListener('click', () => runText('repair'));

$('copy').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('out').value);
    setStatus('Copied.');
  } catch (err) {
    setStatus(`Copy failed: ${err.message}`, false);
  }
});

async function readFile() {
  const file = $('file').files[0];
  if (!file) throw new Error('Pick a file.');
  if (file.size > MAX_FILE_BYTES) throw new Error('File is too large (limit 64 MB).');
  return { name: file.name, bytes: new Uint8Array(await file.arrayBuffer()) };
}

async function runFile(action) {
  try {
    const { name, bytes } = await readFile();
    const mode = actionMode(action);
    setStatus(`Working on ${name}...`);
    const result = await runWorker(action, mode, bytes);
    if (action === 'encode') {
      download(result.data, `${name}.ecc`);
    } else if (action === 'decode') {
      download(result.data, name.replace(/\.ecc$/, '') || 'decoded.bin');
    } else if (action === 'repair') {
      download(result.data, `${name}.repaired`);
    }
    setStatus(summaryText(action, result));
  } catch (err) {
    setStatus(err.message, false);
  }
}

$('encFile').addEventListener('click', () => runFile('encode'));
$('decFile').addEventListener('click', () => runFile('decode'));
$('checkFile').addEventListener('click', () => runFile('check'));
$('repairFile').addEventListener('click', () => runFile('repair'));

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
