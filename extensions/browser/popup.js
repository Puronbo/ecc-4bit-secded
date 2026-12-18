import {
  correctionSummary, decodeMode, encodeMode, fromHex, modeLabel, normalizeMode, toHex,
} from './codec-utils.js';

const MAX_FILE_BYTES = 64 * 1024 * 1024;
const $ = (id) => document.getElementById(id);

function setStatus(message, ok = true) {
  $('status').textContent = message;
  $('status').className = ok ? 'ok' : 'err';
}

function currentMode() {
  return normalizeMode($('mode').value);
}

(async () => {
  try {
    const { mode } = await chrome.storage.sync.get('mode');
    $('mode').value = normalizeMode(mode);
  } catch (err) {
    // Keep the default 4-bit mode if storage is unavailable.
  }
})();

$('enc').addEventListener('click', () => {
  try {
    const mode = currentMode();
    const input = new TextEncoder().encode($('in').value);
    const encoded = encodeMode(mode, input);
    $('out').value = toHex(encoded);
    setStatus(`Encoded ${input.length} -> ${encoded.length} bytes (${modeLabel(mode)}).`);
  } catch (err) {
    setStatus(err.message, false);
  }
});

$('dec').addEventListener('click', () => {
  try {
    const mode = currentMode();
    const input = fromHex($('in').value || $('out').value);
    const result = decodeMode(mode, input);
    $('out').value = new TextDecoder().decode(result.data);
    setStatus(
      `Decoded ${input.length} -> ${result.stats.bytes} bytes (${modeLabel(mode)}), ${correctionSummary(mode, result)}.`,
    );
  } catch (err) {
    setStatus(err.message, false);
  }
});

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

$('encFile').addEventListener('click', async () => {
  try {
    const mode = currentMode();
    const { name, bytes } = await readFile();
    const encoded = encodeMode(mode, bytes);
    download(encoded, `${name}.ecc`);
    setStatus(`Encoded ${bytes.length} -> ${encoded.length} bytes (${modeLabel(mode)}).`);
  } catch (err) {
    setStatus(err.message, false);
  }
});

$('decFile').addEventListener('click', async () => {
  try {
    const mode = currentMode();
    const { name, bytes } = await readFile();
    const result = decodeMode(mode, bytes);
    download(result.data, name.replace(/\.ecc$/, '') || 'decoded.bin');
    setStatus(
      `Decoded ${bytes.length} -> ${result.stats.bytes} bytes (${modeLabel(mode)}), ${correctionSummary(mode, result)}.`,
    );
  } catch (err) {
    setStatus(err.message, false);
  }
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
