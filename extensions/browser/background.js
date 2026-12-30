import { normalizeMode } from './codec-utils.js';

const api = globalThis.browser ?? globalThis.chrome;
const MAX_SELECTION_BYTES = 1024 * 1024;
const DEMO_URL = 'https://ecc-web-demo-u98wjf.freebuff.site';

const MENU_ITEMS = [
  { id: 'ecc-encode', title: 'ECC: encode selection', action: 'encode' },
  { id: 'ecc-decode', title: 'ECC: decode selection', action: 'decode' },
  { id: 'ecc-check', title: 'ECC: check selection', action: 'check' },
  { id: 'ecc-repair', title: 'ECC: repair selection', action: 'repair' },
];

api.runtime.onInstalled.addListener(() => {
  api.contextMenus.removeAll(() => {
    for (const item of MENU_ITEMS) {
      api.contextMenus.create({
        id: item.id,
        title: item.title,
        contexts: ['selection'],
      });
    }
  });
});

api.contextMenus.onClicked.addListener(async (info) => {
  const item = MENU_ITEMS.find((entry) => entry.id === info.menuItemId);
  if (!item) return;

  const text = info.selectionText || '';
  if (new TextEncoder().encode(text).length > MAX_SELECTION_BYTES) {
    await api.storage.session.set({
      pending: { error: 'Selection is too large (limit 1 MB).' },
    });
  } else {
    let mode = '4';
    try {
      const stored = await api.storage.sync.get('mode');
      mode = normalizeMode(stored.mode);
    } catch (err) {
      mode = '4';
    }
    await api.storage.session.set({
      pending: { text, action: item.action, mode, autoDetect: true },
    });
  }
  await api.tabs.create({ url: api.runtime.getURL('result.html') });
});

api.commands.onCommand.addListener(async (command) => {
  if (command === 'open-demo') {
    await api.tabs.create({ url: DEMO_URL });
  }
});
