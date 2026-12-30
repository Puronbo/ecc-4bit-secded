import { test, expect, chromium } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const extDir = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'extensions', 'browser');

async function setInput(page, value) {
  await page.locator('#in').evaluate((el, v) => { el.value = v; }, value);
}

test('popup encodes, decodes, checks, repairs, and checks a file', async () => {
  const context = await chromium.launchPersistentContext('', {
    channel: 'chromium',
    headless: true,
    bypassCSP: true,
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

    await setInput(page, 'hello');
    await page.click('#enc');
    await expect(page.locator('#status')).toContainText('Encoded 20 bytes (4-bit)');
    const hex = await page.inputValue('#out');
    const bytes = hex.split(' ').map((b) => parseInt(b, 16));
    expect(bytes).toHaveLength(20);
    expect(Buffer.from(bytes.slice(0, 4)).toString('latin1')).toBe('ECCF');

    await setInput(page, hex);
    await page.click('#dec');
    await expect(page.locator('#out')).toHaveValue('hello');
    await expect(page.locator('#status')).toContainText('Decoded 5 bytes (4-bit (detected))');

    // Flip one bit in the first payload codeword (byte 12, after the 10-byte header).
    bytes[12] ^= 0x08;
    const broken = bytes.map((b) => b.toString(16).padStart(2, '0')).join(' ');
    await setInput(page, broken);
    await page.click('#check');
    await expect(page.locator('#status')).toContainText('Checked 5 bytes');
    await expect(page.locator('#status')).toContainText('1 corrected bit');

    await page.click('#repair');
    await expect(page.locator('#out')).toHaveValue(hex);
    await expect(page.locator('#status')).toContainText('Repaired 20 bytes');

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
