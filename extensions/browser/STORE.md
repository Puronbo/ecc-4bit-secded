# Store listing notes

## Short description

Encode and decode text or files with SECDED error-correcting codes. Works on
your device only.

## Full description

ECC SECDED adds error-correcting codes to your browser.

- 4-bit mode: extended Hamming [8,4]. Each input byte becomes two bytes.
- 64-bit mode: 64 data bits and 8 check bits in 9 bytes, plus a length word.
- 64-bit raw mode: 64-bit blocks with no length word.

Both codes correct any single-bit error and detect any double-bit error.

Features:

- Encode, decode, check, and repair text from the popup.
- Encode, decode, check, and repair files up to 64 MB in a background worker.
- Right-click a selection to encode, decode, check, or repair it.
- Mode auto-detect for decode, check, and repair.
- Shows corrected bit counts and positions.
- Keyboard shortcuts: Alt+Shift+E opens the popup; Alt+Shift+D opens the web
  demo.

## Privacy

The extension does not collect, store, or send any data. All encoding and
decoding runs locally in your browser. The only stored value is the default
mode setting, kept in browser sync storage. The extension has no network
permissions and makes no network requests.

## Permissions

- `contextMenus`: add encode, decode, check, and repair actions to the
  right-click menu for selected text.
- `storage`: save the default mode and pass a selection to the result page.

## Build packages

Run `python3 tools/build_extension.py` to create:

- `dist/ecc-extension-chrome.zip` (Chrome Web Store, Microsoft Edge Add-ons)
- `dist/ecc-extension-firefox.zip` (Firefox Add-ons)

The Firefox package uses `manifest.firefox.json` with an event page and a
Gecko add-on ID.
