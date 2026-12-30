import {
  correctionSummary, decodeMode, detectMode, encodeWithHeader, fromHex,
  modeLabel, normalizeMode, readHeader, repairMode, toHex,
} from './codec-utils.js';

const api = globalThis.browser ?? globalThis.chrome;
const $ = (id) => document.getElementById(id);

function setStatus(message, ok) {
  $('status').textContent = message;
  $('status').className = ok ? 'ok' : 'err';
}

(async () => {
  try {
    const { pending } = await api.storage.session.get('pending');
    if (!pending) {
      setStatus('No pending action.', false);
      return;
    }
    if (pending.error) {
      setStatus(pending.error, false);
      return;
    }
    const action = ['encode', 'decode', 'check', 'repair'].includes(pending.action)
      ? pending.action
      : null;
    if (!action) throw new Error('Unknown action.');
    const text = typeof pending.text === 'string' ? pending.text : '';
    $('in').value = text;

    let mode = normalizeMode(pending.mode);
    let detected = false;
    if (action === 'encode') {
      const input = new TextEncoder().encode(text);
      const encoded = encodeWithHeader(mode, input);
      $('out').value = toHex(encoded);
      setStatus(`Encoded ${input.length} -> ${encoded.length} bytes (${modeLabel(mode)}).`, true);
    } else {
      const input = fromHex(text);
      const header = readHeader(input);
      if (header !== null) {
        mode = header.mode;
        detected = true;
      } else if (pending.autoDetect) {
        mode = detectMode(input).mode;
        detected = true;
      }
      if (action === 'decode') {
        const result = decodeMode(mode, input);
        $('out').value = new TextDecoder().decode(result.data);
        setStatus(
          `Decoded ${result.stats.bytes} bytes (${modeLabel(mode)}${detected ? ' (detected)' : ''}), ${correctionSummary(mode, result)}.`,
          true,
        );
      } else if (action === 'check') {
        const result = decodeMode(mode, input);
        setStatus(
          `Checked ${result.stats.bytes} bytes (${modeLabel(mode)}${detected ? ' (detected)' : ''}), ${correctionSummary(mode, result)}.`,
          true,
        );
      } else {
        const result = repairMode(mode, input);
        $('out').value = toHex(result.data);
        setStatus(
          `Repaired ${result.data.length} bytes (${modeLabel(mode)}${detected ? ' (detected)' : ''}), ${correctionSummary(mode, result)}.`,
          true,
        );
      }
    }
  } catch (err) {
    setStatus(err.message, false);
  }
})();

$('copy').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText($('out').value);
    setStatus('Copied.', true);
  } catch (err) {
    setStatus(`Copy failed: ${err.message}`, false);
  }
});
