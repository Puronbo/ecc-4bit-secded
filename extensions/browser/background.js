import { normalizeMode } from './codec-utils.js';

const MAX_SELECTION_BYTES = 1024 * 1024;
const DEMO_URL = 'https://ecc-web-demo-u98wjf-preview.freebuff.site';

const MENU_ITEMS = [
  { id: 'ecc-encode', title: 'ECC: encode selection', action: 'encode' },
  { id: 'ecc-decode', title: 'ECC: decode selection', action: 'decode' },
  { id: 'ecc-check', title: 'ECC: check selection', action: 'check' },
  { id: 'ecc-repair', title: 'ECC: repair selection', action: 'repair' },
];

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    for (const item of MENU_ITEMS) {
      chrome.contextMenus.create({
        id: item.id,
        title: item.title,
        contexts: ['selection'],
      });
    }
  });
});

chrome.contextMenus.onClicked.addListener(async (info) => {
  const item = MENU_ITEMS.find((entry) => entry.id === info.menuItemId);
  if (!item) return;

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
    await chrome.storage.session.set({
      pending: { text, action: item.action, mode, autoDetect: true },
    });
  }
  await chrome.tabs.create({ url: chrome.runtime.getURL('result.html') });
});

chrome.commands.onCommand.addListener(async (command) => {
  if (command === 'open-demo') {
    await chrome.tabs.create({ url: DEMO_URL });
  }
});
