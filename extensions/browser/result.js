import {
  correctionSummary, decodeMode, encodeMode, fromHex, modeLabel, normalizeMode, toHex,
} from './codec-utils.js';

const $ = (id) => document.getElementById(id);

function setStatus(message, ok) {
  $('status').textContent = message;
  $('status').className = ok ? 'ok' : 'err';
}

(async () => {
  try {
    const { pending } = await chrome.storage.session.get('pending');
    if (!pending) {
      setStatus('No pending action.', false);
      return;
    }
    if (pending.error) {
      setStatus(pending.error, false);
      return;
    }
    const action = pending.action === 'encode'
      ? 'encode'
      : pending.action === 'decode' ? 'decode' : null;
    if (!action) throw new Error('Unknown action.');
    const mode = normalizeMode(pending.mode);
    const text = typeof pending.text === 'string' ? pending.text : '';
    $('in').value = text;

    if (action === 'encode') {
      const input = new TextEncoder().encode(text);
      const encoded = encodeMode(mode, input);
      $('out').value = toHex(encoded);
      setStatus(`Encoded ${input.length} -> ${encoded.length} bytes (${modeLabel(mode)}).`, true);
    } else {
      const result = decodeMode(mode, fromHex(text));
      $('out').value = new TextDecoder().decode(result.data);
      setStatus(
        `Decoded ${result.stats.bytes} bytes (${modeLabel(mode)}), ${correctionSummary(mode, result)}.`,
        true,
      );
    }
  } catch (err) {
    setStatus(err.message, false);
  }
})();
