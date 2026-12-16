'use strict';

const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { pathToFileURL } = require('node:url');

function loadPlaywright() {
  const envPaths = process.env.NODE_PATH ? process.env.NODE_PATH.split(path.delimiter).filter(Boolean) : [];
  const candidates = [process.cwd(), __dirname, path.resolve(__dirname, '..'), ...envPaths];
  const resolved = require.resolve('playwright', { paths: candidates });
  return require(resolved);
}

const REDTEAM_URL = pathToFileURL(path.join(__dirname, 'sg2_redteam.html')).href;
const CLI_PY = path.resolve(__dirname, '..', 'toolkit', 'surveyguard_cli.py');

(async () => {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const secretInput = '원문노출금지테스트검증확인';
  const errors = [];
  const requests = [];

  try {
    const ctx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) SecretUaTag999 AppleWebKit/605.1.15',
      isMobile: true,
      hasTouch: true,
    });
    await ctx.addInitScript(() => {
      Object.defineProperty(navigator, 'platform', { get: () => 'iPhone' });
    });

    const page = await ctx.newPage();
    const cdp = await ctx.newCDPSession(page);
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('request', (r) => {
      if (!r.url().startsWith('file:') && !r.url().startsWith('blob:')) requests.push(r.url());
    });

    await page.goto(REDTEAM_URL);
    for (let s = 0; s < 3; s++) {
      await page.locator('label.opt').first().tap();
      await page.locator('#btn-next').tap();
    }

    await page.locator('#txt-ans').tap();
    for (const ch of secretInput) {
      for (let k = 0; k < 3; k++) {
        await cdp.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', windowsVirtualKeyCode: 229, nativeVirtualKeyCode: 229, key: 'Process' });
        await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', windowsVirtualKeyCode: 229, nativeVirtualKeyCode: 229, key: 'Process' });
      }
      await cdp.send('Input.insertText', { text: ch });
    }
    await page.locator('#btn-next').tap();

    await page.locator('label.opt').first().tap();
    await page.locator('#btn-next').tap();

    await page.locator('#redteam-summary').waitFor();
    const summaryText = await page.locator('#redteam-summary').innerText();
    const domHtml = await page.evaluate(() => document.documentElement.innerHTML);
    const summary = JSON.parse(summaryText);

    assert.equal(summary.raw_text_retained_bytes, 0);
    assert.equal(summary.platform_bucket, 'ios_webkit');
    assert.equal(summary.keydown_per_syl_bp, 300);
    assert(!domHtml.includes(secretInput), 'Raw typed text leaked in completion DOM');
    assert(!domHtml.includes('SecretUaTag999'), 'Raw UA string leaked in completion DOM');

    const dec = JSON.parse(execFileSync('python', ['-B', CLI_PY, 'verify-token', summary.sg2_token], { encoding: 'utf8' }));
    assert.equal(dec.valid, true, 'Invalid CRC-16 SG2 token from sg2_redteam.html');

    assert.deepEqual(errors, []);
    assert.deepEqual(requests, []);
    console.log(JSON.stringify({ ok: true, token_valid: true, zero_pii_verified: true }));
    await ctx.close();
  } finally {
    await browser.close();
  }
})();
