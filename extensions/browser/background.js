import { normalizeMode } from './codec-utils.js';

const MAX_SELECTION_BYTES = 1024 * 1024;
const DEMO_URL = 'https://ecc-web-demo-u98wjf-preview.freebuff.site';

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: 'ecc-encode',
      title: 'ECC: encode selection',
      contexts: ['selection'],
    });
    chrome.contextMenus.create({
      id: 'ecc-decode',
      title: 'ECC: decode selection',
      contexts: ['selection'],
    });
  });
});

chrome.contextMenus.onClicked.addListener(async (info) => {
  const action = info.menuItemId === 'ecc-encode'
    ? 'encode'
    : info.menuItemId === 'ecc-decode' ? 'decode' : null;
  if (!action) return;

  const text = info.selectionText || '';
  if (new TextEncoder().encode(text).length > MAX_SELECTION_BYTES) {
    await chrome.storage.session.set({
      pending: { error: 'Selection is too large (limit 1 MB).' },
    });
  } else {
    let mode = '4';
    try {
      const stored = await chrome.storage.sync.get('mode');
      mode = normalizeMode(stored.mode);
    } catch (err) {
      mode = '4';
    }
    await chrome.storage.session.set({ pending: { text, action, mode } });
  }
  await chrome.tabs.create({ url: chrome.runtime.getURL('result.html') });
});

chrome.commands.onCommand.addListener(async (command) => {
  if (command === 'open-demo') {
    await chrome.tabs.create({ url: DEMO_URL });
  }
});
