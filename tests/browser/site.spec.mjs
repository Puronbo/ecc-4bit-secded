import { readFileSync } from 'node:fs';
import { test, expect } from '@playwright/test';

const BASE = 'http://127.0.0.1:4173/index.html';

async function setInput(page, selector, value) {
  await page.locator(selector).evaluate((el, v) => { el.value = v; }, value);
}

test('text encode, auto-detect decode, and check output', async ({ page }) => {
  await page.goto(BASE);
  await setInput(page, '#textIn', 'hello');
  await page.click('#encText');
  await expect(page.locator('#textStatus')).toContainText('Encoded 5 -> 20 bytes (4-bit)');
  const hex = await page.inputValue('#textOut');
  expect(hex.split(' ')).toHaveLength(20);

  await setInput(page, '#textIn', '');
  await page.click('#decText');
  await expect(page.locator('#textOut')).toHaveValue('hello');
  await expect(page.locator('#textStatus')).toContainText('Detected 4-bit header');
  await expect(page.locator('#textStatus')).toContainText('Decoded 20 -> 5 bytes');

  await page.click('#clearText');
  await expect(page.locator('#textIn')).toHaveValue('');
  await expect(page.locator('#textOut')).toHaveValue('');
});

test('64-bit mode and bit flip tester', async ({ page }) => {
  await page.goto(BASE);
  await page.selectOption('#mode', '64');
  await setInput(page, '#textIn', 'hello');
  await page.click('#encText');
  await expect(page.locator('#textStatus')).toContainText('Encoded 5 -> 28 bytes (64-bit)');
  const hex = await page.inputValue('#textOut');
  expect(hex.split(' ')).toHaveLength(28);

  await setInput(page, '#textIn', '');
  await page.click('#decText');
  await expect(page.locator('#textOut')).toHaveValue('hello');
  await expect(page.locator('#textStatus')).toContainText('Detected 64-bit header');

  await setInput(page, '#nibble', '5');
  await setInput(page, '#flipBit', '3');
  await page.click('#flipBtn');
  await expect(page.locator('#flipStatus')).toContainText('corrected');
});

test('file encode downloads an .ecc file', async ({ page }) => {
  await page.goto(BASE);
  await page.setInputFiles('#fileIn', {
    name: 'sample.bin',
    mimeType: 'application/octet-stream',
    buffer: Buffer.from('hello'),
  });
  await expect(page.locator('#dropZone')).toContainText('Selected: sample.bin (5 bytes)');
  const downloadPromise = page.waitForEvent('download');
  await page.click('#encFile');
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe('sample.bin.ecc');
  await expect(page.locator('#fileStatus')).toContainText('Encoded 5 -> 20 bytes (4-bit)');
});

test('large file encode and decode use the worker stream', async ({ page }) => {
  await page.goto(BASE);
  const size = 300 * 1024;
  const data = Buffer.alloc(size);
  for (let i = 0; i < size; i++) data[i] = i & 0xff;
  await page.setInputFiles('#fileIn', {
    name: 'big.bin',
    mimeType: 'application/octet-stream',
    buffer: data,
  });
  const encDownload = page.waitForEvent('download');
  await page.click('#encFile');
  const enc = await encDownload;
  expect(enc.suggestedFilename()).toBe('big.bin.ecc');
  const encoded = readFileSync(await enc.path());
  expect(encoded.length).toBe(size * 2 + 10);
  expect(encoded.subarray(0, 4).toString('latin1')).toBe('ECCF');
  await expect(page.locator('#fileStatus')).toContainText(`Encoded ${size} -> ${size * 2 + 10} bytes (4-bit)`);

  await page.setInputFiles('#fileIn', {
    name: 'big.bin.ecc',
    mimeType: 'application/octet-stream',
    buffer: encoded,
  });
  const decDownload = page.waitForEvent('download');
  await page.click('#decFile');
  const dec = await decDownload;
  expect(dec.suggestedFilename()).toBe('big.bin');
  const decoded = readFileSync(await dec.path());
  expect(decoded.equals(data)).toBe(true);
  // With the header the wrong selected mode still decodes.
  await page.selectOption('#mode', '64');
  await page.setInputFiles('#fileIn', {
    name: 'big.bin.ecc',
    mimeType: 'application/octet-stream',
    buffer: encoded,
  });
  const dec2Download = page.waitForEvent('download');
  await page.click('#decFile');
  const dec2 = await dec2Download;
  expect(readFileSync(await dec2.path()).equals(data)).toBe(true);
  await expect(page.locator('#fileStatus')).toContainText('Detected 4-bit header');
  await expect(page.locator('#fileStatus')).toContainText(`Decoded ${size * 2 + 10} -> ${size} bytes (4-bit)`);
});

test('WebAssembly fast path runs the benchmark', async ({ page }) => {
  await page.goto(BASE);
  await page.click('#benchBtn');
  await expect(page.locator('#benchStatus')).toContainText('Pure JS:', { timeout: 30000 });
  await expect(page.locator('#benchStatus')).toContainText('WebAssembly: encode', { timeout: 30000 });
  await expect(page.locator('#benchStatus')).toContainText('ok=true', { timeout: 30000 });
});

test('PWA manifest and service worker are available', async ({ page }) => {
  await page.goto(BASE);
  const manifest = await page.evaluate(async () => {
    const link = document.querySelector('link[rel="manifest"]');
    const res = await fetch(link.href);
    return res.json();
  });
  expect(manifest.name).toContain('ECC');
  expect(manifest.icons.length).toBeGreaterThan(0);
  const sw = await page.evaluate(async () => {
    const reg = await navigator.serviceWorker.ready;
    return Boolean(reg.active);
  });
  expect(sw).toBe(true);
});
