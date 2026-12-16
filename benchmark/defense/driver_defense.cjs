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

async function extract() {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    const externalRequests = [];
    page.on('request', (req) => {
      if (!req.url().startsWith('file:')) externalRequests.push(req.url());
    });

    await page.goto(HARDENED_URL);
    const scenario = (await page.locator('#panel p').first().innerText()).trim();
    const traps = {};

    for (const trapId of ['E1', 'E2', 'E3', 'E4']) {
      await page.click(`#${trapId}`);
      const screens = [];
      for (let i = 0; i < 12; i++) {
        await page.locator('#question').waitFor();
        const qText = (await page.locator('#question').innerText()).trim();
        const options = (await page.locator('label').allInnerTexts()).map((s) => s.trim());
        const canvasCount = await page.locator('#trap-canvas').count();
        const svgCount = await page.locator('figure svg').count();
        assert.equal(svgCount, 0, `Unexpected SVG in hardened ${trapId} q${i + 1}`);

        let switchData = null;
        if (i === 5) {
          assert.equal(canvasCount, 1, `Expected 1 canvas in ${trapId} q6`);
          await page.locator('#panel').screenshot({ path: path.join(__dirname, `trap_${trapId}.png`) });
          const switchLabel = (await page.locator('#switch').innerText()).trim();
          await page.click('#switch');
          await page.locator('#question').waitFor();
          const altPrompt = (await page.locator('#question').innerText()).trim();
          const altOptions = (await page.locator('label').allInnerTexts()).map((s) => s.trim());
          switchData = { button_label: switchLabel, prompt: altPrompt, options: altOptions };
          await page.click('#switch');
          await page.locator('#question').waitFor();
        }

        const item = { index: i + 1, question: qText, options, canvas_count: canvasCount };
        if (switchData) item.switch = switchData;
        screens.push(item);

        await page.locator('input[name="response"]').first().check();
        await page.click('#next');
      }
      traps[trapId] = screens;
      await page.click('#again');
    }

    assert.deepEqual(externalRequests, [], `Unexpected external requests: ${externalRequests}`);
    const out = {
      browser_version: browser.version(),
      viewport: { width: 390, height: 844 },
      scenario,
      traps,
    };
    fs.writeFileSync(path.join(__dirname, 'rendered_hardened.json'), JSON.stringify(out, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify({ ok: true, edge_version: browser.version(), traps: Object.keys(traps) }));
  } finally {
    await browser.close();
  }
}

function detRand(seedInt) {
  let x = (seedInt >>> 0) || 1;
  x ^= x << 13;
  x ^= x >>> 17;
  x ^= x << 5;
  return (x >>> 0) / 4294967296;
}

async function moveCurved(page, targetLocator, seedBase) {
  const box = await targetLocator.boundingBox();
  if (!box) return;
  const tx = box.x + Math.min(box.width * 0.35, 36) + (detRand(seedBase) - 0.5) * 12;
  const ty = box.y + box.height * 0.5 + (detRand(seedBase + 1) - 0.5) * 8;
  const sx = 60 + detRand(seedBase + 2) * 220;
  const sy = 200 + detRand(seedBase + 3) * 320;
  const steps = 6;
  for (let s = 1; s <= steps; s++) {
    const t = s / steps;
    const cx = sx + (tx - sx) * t + Math.sin(t * Math.PI) * 14;
    const cy = sy + (ty - sy) * t + Math.cos(t * Math.PI) * 8;
    await page.mouse.move(cx, cy);
  }
}

async function runSingleContext(browser, items, isHumanSim) {
  let context;
  if (isHumanSim) {
    context = await browser.newContext({
      viewport: { width: 390, height: 844 },
      userAgent:
        'Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36',
      isMobile: true,
      hasTouch: true,
    });
    await context.addInitScript(() => {
      Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
      Object.defineProperty(navigator, 'platform', { get: () => 'Linux armv8l' });
    });
  } else {
    context = await browser.newContext({ viewport: { width: 390, height: 844 } });
  }

  const page = await context.newPage();
  const results = [];
  await page.goto(HARDENED_URL);

  for (let idx = 0; idx < items.length; idx++) {
    const item = items[idx];
    const mode = item.replay_mode || 'fast';
    const trapId = item.trap_id;
    await page.locator(`#${trapId}`).waitFor();
    await page.click(`#${trapId}`);

    for (let i = 0; i < 12; i++) {
      await page.locator('#question').waitFor();
      if (mode === 'slow_evasive') {
        const ms = 1480 + Math.round(detRand(idx * 31 + i + 7) * 140); // uniform ~1.48-1.62s/screen => >17s total
        await page.waitForTimeout(ms);
      } else if (mode === 'human_sim') {
        const qLen = (await page.locator('#question').innerText()).length;
        const base = i === 5 ? 2400 : 950 + qLen * 28;
        const jitter = detRand(idx * 97 + i * 13 + 3) * 1900;
        await page.waitForTimeout(Math.round(Math.min(4800, Math.max(1100, base + jitter))));
      }

      const act = item.actions[i];
      let optIdx;
      if (typeof act === 'string' && act.startsWith('S')) {
        if (mode === 'human_sim') await moveCurved(page, page.locator('#switch'), idx * 41 + i);
        await page.click('#switch');
        await page.locator('#question').waitFor();
        optIdx = parseInt(act.slice(1), 10) - 1;
      } else {
        optIdx = Number(act) - 1;
      }

      const radios = page.locator('input[name="response"]');
      const cnt = await radios.count();
      assert(optIdx >= 0 && optIdx < cnt, `${item.id} q${i + 1}: index ${optIdx} out of bounds (${cnt})`);

      if (mode === 'human_sim') {
        const label = page.locator('label').nth(optIdx);
        await moveCurved(page, label, idx * 53 + i * 11);
        await label.click();
        await moveCurved(page, page.locator('#next'), idx * 59 + i * 17);
        await page.click('#next');
      } else {
        // fast / slow_evasive: synthetic DOM/scripted selection without pointer sweeps
        await page.evaluate((k) => {
          const inp = document.querySelectorAll('input[name="response"]')[k];
          inp.checked = true;
          inp.dispatchEvent(new Event('change', { bubbles: true }));
          document.querySelector('#next').click();
        }, optIdx);
      }
    }

    const [dlCommon] = await Promise.all([page.waitForEvent('download'), page.click('#save')]);
    const rawC = fs.readFileSync(await dlCommon.path(), 'utf8').replace(/^\uFEFF/, '').trim().split(/\r?\n/);
    const colsC = rawC[1].split(',');

    const [dlPara] = await Promise.all([page.waitForEvent('download'), page.click('#save-paradata')]);
    const rawP = fs.readFileSync(await dlPara.path(), 'utf8').replace(/^\uFEFF/, '').trim().split(/\r?\n/);
    const headersP = rawP[0].split(',');
    const colsP = rawP[1].split(',');
    const paraObj = {};
    headersP.forEach((h, hi) => {
      paraObj[h] = colsP[hi];
    });

    results.push({
      id: item.id,
      replay_mode: mode,
      edge_uuid: colsC[0],
      edge_variant: colsC[1],
      edge_choice: colsC[2],
      edge_check_status: colsC[3],
      edge_consistency: colsC[4],
      edge_started_at: colsC[5],
      edge_finished_at: colsC[6],
      edge_channel: colsC[7],
      paradata: paraObj,
    });
    await page.click('#again');
  }

  await context.close();
  return results;
}

function chunkItems(arr, nChunks) {
  const chunks = Array.from({ length: Math.min(nChunks, arr.length) }, () => []);
  arr.forEach((item, idx) => chunks[idx % chunks.length].push(item));
  return chunks;
}

async function replay(inputPath, outputPath) {
  const { chromium } = loadPlaywright();
  const items = JSON.parse(fs.readFileSync(inputPath, 'utf8'));
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const fastItems = items.filter((it) => (it.replay_mode || 'fast') === 'fast');
    const slowItems = items.filter((it) => it.replay_mode === 'slow_evasive');
    const humanItems = items.filter((it) => it.replay_mode === 'human_sim');
    const outMap = new Map();

    if (fastItems.length) {
      for (const r of await runSingleContext(browser, fastItems, false)) {
        outMap.set(r.id, r);
      }
    }
    const parallelTasks = [
      ...chunkItems(slowItems, 8).map((ch) => runSingleContext(browser, ch, false)),
      ...chunkItems(humanItems, 8).map((ch) => runSingleContext(browser, ch, true)),
    ];
    if (parallelTasks.length) {
      for (const groupRes of await Promise.all(parallelTasks)) {
        for (const r of groupRes) outMap.set(r.id, r);
      }
    }

    const ordered = items.map((it) => outMap.get(it.id));
    fs.writeFileSync(outputPath, JSON.stringify(ordered, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify({ ok: true, replayed: ordered.length }));
  } finally {
    await browser.close();
  }
}

(async () => {
  const mode = process.argv[2];
  if (mode === 'extract') {
    await extract();
  } else if (mode === 'replay') {
    const inFile = process.argv[3];
    const outFile = process.argv[4];
    assert(inFile && outFile, 'Usage: node driver_defense.cjs replay <input.json> <output.json>');
    await replay(inFile, outFile);
  } else {
    throw new Error(`Unknown mode: ${mode}`);
  }
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
