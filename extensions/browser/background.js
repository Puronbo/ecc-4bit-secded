import { encode, decode } from './ecc.js';

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({ id: 'ecc-encode', title: 'ECC: encode selection', contexts: ['selection'] });
  chrome.contextMenus.create({ id: 'ecc-decode', title: 'ECC: decode selection', contexts: ['selection'] });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  const text = info.selectionText || '';
  const action = info.menuItemId === 'ecc-encode' ? 'encode' : 'decode';
  await chrome.storage.session.set({ pending: { text, action, mode: '4' } });
  const url = chrome.runtime.getURL('result.html');
  await chrome.tabs.create({ url });
});