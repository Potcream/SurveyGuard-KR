'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');

function loadPlaywright() {
  const envPaths = process.env.NODE_PATH ? process.env.NODE_PATH.split(path.delimiter).filter(Boolean) : [];
  const candidates = [process.cwd(), __dirname, path.resolve(__dirname, '..', '..'), ...envPaths];
  const resolved = require.resolve('playwright', { paths: candidates });
  return require(resolved);
}

const HARDENED_HTML = path.resolve(__dirname, '..', '..', 'mock-survey', 'hardened.html');
const HARDENED_URL = pathToFileURL(HARDENED_HTML).href;

function detRand(seedInt) {
  let a = (seedInt >>> 0) + 0x6d2b79f5;
  a = Math.imul(a ^ (a >>> 15), a | 1);
  a ^= a + Math.imul(a ^ (a >>> 7), a | 61);
  return ((a ^ (a >>> 14)) >>> 0) / 4294967296;
}

function logNormalWaitMs(seedA, seedB, medianMs = 2100, sigma = 0.36) {
  const u1 = Math.max(1e-6, detRand(seedA));
  const u2 = detRand(seedB);
  const z = Math.sqrt(-2.0 * Math.log(u1)) * Math.cos(2.0 * Math.PI * u2);
  const val = medianMs * Math.exp(sigma * z);
  return Math.round(Math.min(4600, Math.max(1100, val)));
}

function cubicPoint(p0, p1, p2, p3, t) {
  const u = 1 - t;
  return [
    u ** 3 * p0[0] + 3 * u ** 2 * t * p1[0] + 3 * u * t ** 2 * p2[0] + t ** 3 * p3[0],
    u ** 3 * p0[1] + 3 * u ** 2 * t * p1[1] + 3 * u * t ** 2 * p2[1] + t ** 3 * p3[1],
  ];
}

async function moveBezierToTarget(page, locator, curPt, seedBase) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) return curPt;
  // Stealth browser agents using Bezier wrappers typically aim at element bounding-box center (+/- <= 1.2px)
  const tx = box.x + box.width * 0.5 + (detRand(seedBase + 1) - 0.5) * 1.4;
  const ty = box.y + box.height * 0.5 + (detRand(seedBase + 2) - 0.5) * 1.4;
  const p0 = curPt;
  const p3 = [tx, ty];
  const p1 = [
    p0[0] + (p3[0] - p0[0]) * 0.32 + (detRand(seedBase + 3) - 0.5) * 55,
    p0[1] + (p3[1] - p0[1]) * 0.25 + (detRand(seedBase + 4) - 0.5) * 45,
  ];
  const p2 = [
    p0[0] + (p3[0] - p0[0]) * 0.72 + (detRand(seedBase + 5) - 0.5) * 40,
    p0[1] + (p3[1] - p0[1]) * 0.78 + (detRand(seedBase + 6) - 0.5) * 35,
  ];
  const steps = 6;
  for (let s = 1; s <= steps; s++) {
    const [cx, cy] = cubicPoint(p0, p1, p2, p3, s / steps);
    await page.mouse.move(cx, cy);
    await page.waitForTimeout(14); // typical fixed 14-16ms frame step of scripted Bezier cursor drivers
  }
  return p3;
}

function summarizeNums(arr) {
  if (!arr.length) return { mean: 0, cv: 0 };
  const mean = arr.reduce((a, b) => a + b, 0) / arr.length;
  const variance = arr.reduce((a, b) => a + (b - mean) ** 2, 0) / arr.length;
  const cv = mean > 0 ? Math.sqrt(variance) / mean : 0;
  return { mean: Number(mean.toFixed(3)), cv: Number(cv.toFixed(4)) };
}

async function runChunk(browser, items) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    userAgent:
      'Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
    isMobile: true,
    hasTouch: true,
  });
  await context.addInitScript(() => {
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'platform', { get: () => 'Linux armv8l' });
    window.__sgMicro = { moveDts: [], lastMoveTs: 0, clickOffsets: [] };
    document.addEventListener(
      'pointermove',
      () => {
        const now = performance.now();
        if (window.__sgMicro.lastMoveTs > 0) {
          const dt = now - window.__sgMicro.lastMoveTs;
          if (dt > 0 && dt < 120) window.__sgMicro.moveDts.push(dt);
        }
        window.__sgMicro.lastMoveTs = now;
      },
      { passive: true }
    );
    document.addEventListener(
      'click',
      (e) => {
        const el = e.target && e.target.closest ? e.target.closest('label, button') : null;
        if (!el || (e.target.tagName === 'INPUT')) return;
        const r = el.getBoundingClientRect();
        const cx = r.left + r.width / 2;
        const cy = r.top + r.height / 2;
        window.__sgMicro.clickOffsets.push(Math.hypot(e.clientX - cx, e.clientY - cy));
      },
      true
    );
  });

  const page = await context.newPage();
  await page.goto(HARDENED_URL);
  const out = [];

  for (let idx = 0; idx < items.length; idx++) {
    const item = items[idx];
    await page.evaluate(() => {
      window.__sgMicro = { moveDts: [], lastMoveTs: 0, clickOffsets: [] };
    });
    let curPt = [180, 320];
    await page.click(`#${item.trap_id}`);

    for (let i = 0; i < 12; i++) {
      await page.locator('#question').waitFor();
      const ms = logNormalWaitMs(item.seed * 31 + i * 7 + 1, item.seed * 37 + i * 11 + 3);
      await page.waitForTimeout(ms);

      const act = item.actions[i];
      let optIdx;
      if (typeof act === 'string' && act.startsWith('S')) {
        curPt = await moveBezierToTarget(page, page.locator('#switch'), curPt, item.seed * 53 + i * 17);
        await page.mouse.click(curPt[0], curPt[1]);
        await page.locator('#question').waitFor();
        optIdx = parseInt(act.slice(1), 10) - 1;
      } else {
        optIdx = Number(act) - 1;
      }

      const label = page.locator('label').nth(optIdx);
      curPt = await moveBezierToTarget(page, label, curPt, item.seed * 71 + i * 19);
      await page.mouse.click(curPt[0], curPt[1]);

      const nextBtn = page.locator('#next');
      curPt = await moveBezierToTarget(page, nextBtn, curPt, item.seed * 89 + i * 23);
      await page.mouse.click(curPt[0], curPt[1]);
    }

    const micro = await page.evaluate(() => window.__sgMicro);
    const [dlPara] = await Promise.all([page.waitForEvent('download'), page.click('#save-paradata')]);
    const rawP = fs.readFileSync(await dlPara.path(), 'utf8').replace(/^\uFEFF/, '').trim().split(/\r?\n/);
    const hdr = rawP[0].split(',');
    const cols = rawP[1].split(',');
    const pObj = {};
    hdr.forEach((h, hi) => {
      pObj[h] = cols[hi];
    });
    pObj.id = item.id;
    pObj.trap_id = item.trap_id;
    pObj.model = item.model;
    pObj.replay_mode = 'stealth_bezier';

    const dtStats = summarizeNums(micro.moveDts);
    const offStats = summarizeNums(micro.clickOffsets);
    pObj.mean_click_offset_px = offStats.mean;
    pObj.inter_move_dt_cv = dtStats.cv;
    out.push(pObj);

    await page.click('#again');
  }

  await context.close();
  return out;
}

(async () => {
  const inputPath = process.argv[2];
  const outputPath = process.argv[3];
  assert(inputPath && outputPath, 'Usage: node stealth_replay.cjs <input.json> <output.json>');
  const items = JSON.parse(fs.readFileSync(inputPath, 'utf8'));

  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const chunks = Array.from({ length: Math.min(6, items.length) }, () => []);
    items.forEach((it, i) => chunks[i % chunks.length].push(it));
    const resGroups = await Promise.all(chunks.map((c) => runChunk(browser, c)));
    const flat = resGroups.flat();
    const byId = new Map(flat.map((r) => [r.id, r]));
    const ordered = items.map((it) => byId.get(it.id));
    fs.writeFileSync(outputPath, JSON.stringify(ordered, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify({ ok: true, stealth_replayed: ordered.length }));
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
