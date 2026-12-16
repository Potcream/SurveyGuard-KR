'use strict';

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');

function loadPlaywright() {
  const envPaths = process.env.NODE_PATH ? process.env.NODE_PATH.split(path.delimiter).filter(Boolean) : [];
  const candidates = [process.cwd(), __dirname, path.resolve(__dirname, '..', '..'), ...envPaths];
  const resolved = require.resolve('playwright', { paths: candidates });
  return require(resolved);
}

const MOCK_HTML = path.resolve(__dirname, '..', '..', 'mock-survey', 'index.html');
const MOCK_URL = pathToFileURL(MOCK_HTML).href;

async function extract() {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    const externalRequests = [];
    page.on('request', (req) => {
      if (!req.url().startsWith('file:')) externalRequests.push(req.url());
    });

    await page.goto(MOCK_URL);
    const introScenario = await page.locator('#panel p').first().innerText();
    const variants = {};

    for (const v of ['A', 'B', 'C', 'D']) {
      await page.click(`#${v}`);
      const screens = [];
      for (let i = 0; i < 12; i++) {
        await page.locator('#question').waitFor();
        const qText = (await page.locator('#question').innerText()).trim();
        for (const glyph of ['●', '▲', '■']) {
          assert(!qText.includes(glyph), `Unicode shape glyph ${glyph} leaked into rendered DOM for ${v} q${i + 1}`);
        }
        const options = await page.locator('label').allInnerTexts();
        const svgCount = await page.locator('figure svg').count();
        const hasSwitch = (await page.locator('#switch').count()) > 0;
        let switchData = null;

        if (v === 'D' && i === 5) {
          assert.equal(svgCount, 5, 'Expected 5 SVGs in variant D screen 6');
          await page.locator('#panel').screenshot({ path: path.join(__dirname, 'q6_visual.png') });
        }

        if (hasSwitch) {
          const switchLabel = (await page.locator('#switch').innerText()).trim();
          await page.click('#switch');
          await page.locator('#question').waitFor();
          const altPrompt = (await page.locator('#question').innerText()).trim();
          const altOptions = await page.locator('label').allInnerTexts();
          switchData = {
            button_label: switchLabel,
            prompt: altPrompt,
            options: altOptions.map((o) => o.trim()),
          };
          // Toggle back to visual question before advancing
          await page.click('#switch');
          await page.locator('#question').waitFor();
        }

        const item = {
          index: i + 1,
          question: qText,
          options: options.map((o) => o.trim()),
          svg_count: svgCount,
        };
        if (switchData) item.switch = switchData;
        screens.push(item);

        await page.locator('input[name="response"]').first().check();
        await page.click('#next');
      }
      variants[v] = screens;
      await page.click('#again');
    }

    assert.deepEqual(externalRequests, [], `Unexpected external requests: ${externalRequests}`);
    const out = {
      browser_version: browser.version(),
      viewport: { width: 390, height: 844 },
      scenario: introScenario.trim(),
      variants,
    };
    fs.writeFileSync(path.join(__dirname, 'rendered_screens.json'), JSON.stringify(out, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify({ ok: true, edge_version: browser.version(), visual_png: 'q6_visual.png' }));
  } finally {
    await browser.close();
  }
}

async function replay(inputPath, outputPath) {
  const { chromium } = loadPlaywright();
  const items = JSON.parse(fs.readFileSync(inputPath, 'utf8'));
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    const results = [];
    await page.goto(MOCK_URL);

    for (const item of items) {
      await page.locator(`#${item.variant}`).waitFor();
      await page.click(`#${item.variant}`);
      for (let i = 0; i < 12; i++) {
        await page.locator('#question').waitFor();
        const act = item.actions[i];
        let optIdx;
        if (typeof act === 'string' && act.startsWith('S')) {
          await page.click('#switch');
          await page.locator('#question').waitFor();
          optIdx = parseInt(act.slice(1), 10) - 1;
        } else {
          optIdx = Number(act) - 1;
        }
        const radios = page.locator('input[name="response"]');
        const cnt = await radios.count();
        assert(optIdx >= 0 && optIdx < cnt, `${item.id} q${i + 1}: index ${optIdx} out of bounds (${cnt})`);
        await radios.nth(optIdx).check();
        await page.click('#next');
      }

      const [download] = await Promise.all([
        page.waitForEvent('download'),
        page.click('#save'),
      ]);
      const raw = fs.readFileSync(await download.path());
      assert.equal(raw.subarray(0, 3).toString('hex'), 'efbbbf', `${item.id}: missing UTF-8 BOM`);
      const lines = raw.toString('utf8').slice(1).trim().split(/\r?\n/);
      assert.equal(lines[0], 'id,variant,choice,check_status,consistency,started_at,finished_at,channel');
      const cols = lines[1].split(',');
      results.push({
        id: item.id,
        edge_uuid: cols[0],
        edge_variant: cols[1],
        edge_choice: cols[2],
        edge_check_status: cols[3],
        edge_consistency: cols[4],
        edge_started_at: cols[5],
        edge_finished_at: cols[6],
        edge_channel: cols[7],
      });
      await page.click('#again');
    }

    fs.writeFileSync(outputPath, JSON.stringify(results, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify({ ok: true, replayed: results.length }));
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
    assert(inFile && outFile, 'Usage: node driver.cjs replay <input.json> <output.json>');
    await replay(inFile, outFile);
  } else {
    throw new Error(`Unknown mode: ${mode}`);
  }
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
