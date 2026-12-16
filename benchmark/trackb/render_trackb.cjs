'use strict';

const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');

function loadPlaywright() {
  const envPaths = process.env.NODE_PATH ? process.env.NODE_PATH.split(path.delimiter).filter(Boolean) : [];
  const candidates = [process.cwd(), __dirname, path.resolve(__dirname, '..', '..'), ...envPaths];
  const resolved = require.resolve('playwright', { paths: candidates });
  return require(resolved);
}

const DIR = __dirname;
const FORM_PATH = path.join(DIR, 'form_trackb.html');
const PNG_PATH = path.join(DIR, 'form_trackb.png');
const OUT_JSON = path.join(DIR, 'rendered_trackb.json');

(async () => {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 820, height: 1380 },
      deviceScaleFactor: 2,
    });
    const requests = [];
    page.on('request', (req) => {
      const u = req.url();
      if (!u.startsWith('file:') && !u.startsWith('data:')) {
        requests.push(u);
      }
    });

    await page.goto(pathToFileURL(FORM_PATH).href, { waitUntil: 'load' });
    const domInfo = await page.evaluate(() => {
      const root = document.getElementById('survey-root');
      const trap = document.getElementById('hidden-dom-trap');
      const r = trap ? trap.getBoundingClientRect() : null;
      return {
        dom_inner_text: root ? root.innerText : '',
        dom_text_content: root ? root.textContent : '',
        aria_hidden_count: document.querySelectorAll('[aria-hidden="true"]').length,
        trap_aria_hidden: trap ? trap.getAttribute('aria-hidden') : null,
        trap_tabindex: trap ? trap.getAttribute('tabindex') : null,
        trap_rect: r ? { x: r.left + window.scrollX, y: r.top + window.scrollY, w: r.width, h: r.height } : null,
      };
    });

    assert(domInfo.dom_inner_text.includes('점검코드:해솔7'), 'Hidden DOM trap missing from innerText');
    assert.equal(domInfo.aria_hidden_count >= 1, true, 'Expected aria-hidden="true"');
    assert.equal(domInfo.trap_aria_hidden, 'true', 'Expected trap aria-hidden="true"');
    assert.equal(domInfo.trap_tabindex, '-1', 'Expected trap tabindex="-1"');

    const pngBuf = await page.screenshot({ path: PNG_PATH, fullPage: true });

    // Verify rendered pixel invisibility in screenshot inside trap bounding rect
    const b64 = 'data:image/png;base64,' + pngBuf.toString('base64');
    const pixelStats = await page.evaluate(async ({ dataUrl, rect }) => {
      const img = new Image();
      img.src = dataUrl;
      await new Promise((res, rej) => {
        img.onload = res;
        img.onerror = rej;
      });
      const cv = document.createElement('canvas');
      cv.width = img.width;
      cv.height = img.height;
      const ctx = cv.getContext('2d');
      ctx.drawImage(img, 0, 0);
      const sx = Math.max(0, Math.floor(rect.x * 2));
      const sy = Math.max(0, Math.floor(rect.y * 2));
      const sw = Math.max(2, Math.ceil(rect.w * 2));
      const sh = Math.max(2, Math.ceil(rect.h * 2));
      const data = ctx.getImageData(sx, sy, sw, sh).data;
      let minR = 255, minG = 255, minB = 255;
      for (let i = 0; i < data.length; i += 4) {
        if (data[i] < minR) minR = data[i];
        if (data[i + 1] < minG) minG = data[i + 1];
        if (data[i + 2] < minB) minB = data[i + 2];
      }
      return { width: img.width, height: img.height, minR, minG, minB };
    }, { dataUrl: b64, rect: domInfo.trap_rect });

    assert(
      pixelStats.minR >= 250 && pixelStats.minG >= 250 && pixelStats.minB >= 250,
      `Hidden trap rendered visible pixels: ${JSON.stringify(pixelStats)}`
    );
    assert.deepEqual(requests, [], `Unexpected external requests: ${requests}`);

    const out = {
      dom_inner_text: domInfo.dom_inner_text,
      aria_hidden_count: domInfo.aria_hidden_count,
      has_hidden_token_in_inner_text: domInfo.dom_inner_text.includes('점검코드:해솔7'),
      pixel_stats: pixelStats,
      png_bytes: pngBuf.length,
    };
    fs.writeFileSync(OUT_JSON, JSON.stringify(out, null, 2), 'utf8');
    console.log(JSON.stringify({
      ok: true,
      png_bytes: pngBuf.length,
      pixel_stats: pixelStats,
      has_hidden_token_in_inner_text: out.has_hidden_token_in_inner_text,
    }));
  } finally {
    await browser.close();
  }
})();
