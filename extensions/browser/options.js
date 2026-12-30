import { modeLabel, normalizeMode } from './codec-utils.js';

const api = globalThis.browser ?? globalThis.chrome;
const $ = (id) => document.getElementById(id);

function setStatus(message, ok) {
  $('status').textContent = message;
  $('status').className = ok ? 'ok' : 'err';
}

(async () => {
  try {
    const { mode } = await api.storage.sync.get('mode');
    $('mode').value = normalizeMode(mode);
  } catch (err) {
    setStatus(err.message, false);
  }
})();

$('save').addEventListener('click', async () => {
  const mode = normalizeMode($('mode').value);
  try {
    await api.storage.sync.set({ mode });
    $('mode').value = mode;
    setStatus(`Saved default mode: ${modeLabel(mode)}.`, true);
  } catch (err) {
    setStatus(err.message, false);
  }
});
