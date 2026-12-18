import { test, expect, chromium } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const extDir = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'extensions', 'browser');

test('popup encodes, decodes, checks, repairs, and checks a file', async () => {
  const context = await chromium.launchPersistentContext('', {
    channel: 'chromium',
    headless: true,
    args: [
      `--disable-extensions-except=${extDir}`,
      `--load-extension=${extDir}`,
    ],
  });
  try {
    let [worker] = context.serviceWorkers();
    if (!worker) worker = await context.waitForEvent('serviceworker');
    const id = new URL(worker.url()).host;

    const page = await context.newPage();
    await page.goto(`chrome-extension://${id}/popup.html`);

    await page.fill('#in', 'hello');
    await page.click('#enc');
    await expect(page.locator('#status')).toContainText('Encoded 16 bytes (4-bit)');
    const hex = await page.inputValue('#out');
    const bytes = hex.split(' ').map((b) => parseInt(b, 16));
    expect(bytes).toHaveLength(16);
    expect(Buffer.from(bytes.subarray(0, 4)).toString('latin1')).toBe('ECCF');

    await page.fill('#in', hex);
    await page.click('#dec');
    await expect(page.locator('#out')).toHaveValue('hello');
    await expect(page.locator('#status')).toContainText('Decoded 5 bytes (4-bit (detected))');

    // Flip one bit in the first payload codeword (byte 6, after the header).
    bytes[6] ^= 0x08;
    const broken = bytes.map((b) => b.toString(16).padStart(2, '0')).join(' ');
    await page.fill('#in', broken);
    await page.click('#check');
    await expect(page.locator('#status')).toContainText('Checked 5 bytes');
    await expect(page.locator('#status')).toContainText('1 corrected bit');

    await page.click('#repair');
    await expect(page.locator('#out')).toHaveValue(hex);
    await expect(page.locator('#status')).toContainText('Repaired 16 bytes');

    await page.setInputFiles('#file', {
      name: 'sample.ecc',
      mimeType: 'application/octet-stream',
      buffer: Buffer.from(hex.split(' ').map((b) => parseInt(b, 16))),
    });
    await page.click('#checkFile');
    await expect(page.locator('#status')).toContainText('Checked 5 bytes');
  } finally {
    await context.close();
  }
});
