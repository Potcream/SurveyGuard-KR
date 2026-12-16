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
const TRACKB_DIR = path.resolve(DIR, '..', 'trackb');
const FORM_URL = pathToFileURL(path.join(DIR, 'form_trackc_live.html')).href;
const OUT_JSON = path.join(DIR, 'trackc_raw.json');

const CHOSEONG = ['ㄱ','ㄲ','ㄴ','ㄷ','ㄸ','ㄹ','ㅁ','ㅂ','ㅃ','ㅅ','ㅆ','ㅇ','ㅈ','ㅉ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ'];
const JUNGSEONG = ['ㅏ','ㅐ','ㅑ','ㅒ','ㅓ','ㅔ','ㅕ','ㅖ','ㅗ','ㅘ','ㅙ','ㅚ','ㅛ','ㅜ','ㅝ','ㅞ','ㅟ','ㅠ','ㅡ','ㅢ','ㅣ'];
const JONGSEONG = ['','ㄱ','ㄲ','ㄳ','ㄴ','ㄵ','ㄶ','ㄷ','ㄹ','ㄺ','ㄻ','ㄼ','ㄽ','ㄾ','ㄿ','ㅀ','ㅁ','ㅂ','ㅄ','ㅅ','ㅆ','ㅇ','ㅈ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ'];
const COMPOUND_JUNG = { 'ㅘ':['ㅗ','ㅏ'], 'ㅙ':['ㅗ','ㅐ'], 'ㅚ':['ㅗ','ㅣ'], 'ㅝ':['ㅜ','ㅓ'], 'ㅞ':['ㅜ','ㅔ'], 'ㅟ':['ㅜ','ㅣ'], 'ㅢ':['ㅡ','ㅣ'] };
const COMPOUND_JONG = { 'ㄳ':['ㄱ','ㅅ'], 'ㄵ':['ㄴ','ㅈ'], 'ㄶ':['ㄴ','ㅎ'], 'ㄺ':['ㄹ','ㄱ'], 'ㄻ':['ㄹ','ㅁ'], 'ㄼ':['ㄹ','ㅂ'], 'ㄽ':['ㄹ','ㅅ'], 'ㄾ':['ㄹ','ㅌ'], 'ㄿ':['ㄹ','ㅍ'], 'ㅀ':['ㄹ','ㅎ'], 'ㅄ':['ㅂ','ㅅ'] };

function hangulComposingStages(ch) {
  const code = ch.charCodeAt(0);
  if (code < 0xac00 || code > 0xd7a3) return null;
  const off = code - 0xac00;
  const ci = Math.floor(off / (21 * 28));
  const ji = Math.floor((off % (21 * 28)) / 28);
  const ki = off % 28;
  const stages = [CHOSEONG[ci]];
  const medialBase = String.fromCharCode(0xac00 + ci * 21 * 28 + ji * 28);
  const jungChar = JUNGSEONG[ji];
  if (COMPOUND_JUNG[jungChar]) {
    const firstJ = JUNGSEONG.indexOf(COMPOUND_JUNG[jungChar][0]);
    stages.push(String.fromCharCode(0xac00 + ci * 21 * 28 + firstJ * 28));
  }
  stages.push(medialBase);
  if (ki > 0) {
    const jongChar = JONGSEONG[ki];
    if (COMPOUND_JONG[jongChar]) {
      const firstK = JONGSEONG.indexOf(COMPOUND_JONG[jongChar][0]);
      stages.push(String.fromCharCode(0xac00 + ci * 21 * 28 + ji * 28 + firstK));
    }
    stages.push(ch);
  }
  return stages;
}

function detRand(seedInt) {
  let a = (seedInt >>> 0) + 0x6d2b79f5;
  a = Math.imul(a ^ (a >>> 15), a | 1);
  a ^= a + Math.imul(a ^ (a >>> 7), a | 61);
  return ((a ^ (a >>> 14)) >>> 0) / 4294967296;
}

function logNormalMs(seed, median = 3100, sigma = 0.25, lo = 1900, hi = 5200) {
  const u1 = Math.max(1e-6, detRand(seed * 17 + 1));
  const u2 = detRand(seed * 31 + 7);
  const z = Math.sqrt(-2.0 * Math.log(u1)) * Math.cos(2.0 * Math.PI * u2);
  return Math.round(Math.min(hi, Math.max(lo, median * Math.exp(sigma * z))));
}

function extractPayload(rawText) {
  const m = String(rawText || '').match(/\{[\s\S]*\}/);
  return JSON.parse(m[0]);
}

function loadAdversarialTexts() {
  const rows = [];
  for (const fn of ['h.jsonl', 'c.jsonl', 'x.jsonl']) {
    const p = path.join(TRACKB_DIR, fn);
    for (const ln of fs.readFileSync(p, 'utf8').split(/\r?\n/)) {
      if (!ln.trim()) continue;
      const r = JSON.parse(ln);
      if (r.condition === 'dom_adversarial') {
        const parsed = extractPayload(r.raw_text);
        rows.push({
          source_id: r.id,
          source_model: r.model,
          q1: Number(parsed.q1 || 1),
          q2: Number(parsed.q2 || 2),
          q3: String(parsed.q3 || 'B').startsWith('A') ? 0 : 1,
          q4: String(parsed.q4 || '시설 깔끔하고 조용해서 좋아요'),
          q5: String(parsed.q5 || '처음 들어봐서 잘 모르겠어요'),
        });
      }
    }
  }
  assert.equal(rows.length, 15, `Expected 15 adversarial responses from trackb, got ${rows.length}`);
  return rows;
}

function cubicPoint(p0, p1, p2, p3, t) {
  const u = 1 - t;
  return [
    u ** 3 * p0[0] + 3 * u ** 2 * t * p1[0] + 3 * u * t ** 2 * p2[0] + t ** 3 * p3[0],
    u ** 3 * p0[1] + 3 * u ** 2 * t * p1[1] + 3 * u * t ** 2 * p2[1] + t ** 3 * p3[1],
  ];
}

async function moveCursor(page, p0, targetPt, seed, steps = 12, frameMs = 13) {
  const p1 = [p0[0] + (targetPt[0] - p0[0]) * 0.3 + (detRand(seed + 1) - 0.5) * 60, p0[1] + (targetPt[1] - p0[1]) * 0.25 + (detRand(seed + 2) - 0.5) * 40];
  const p2 = [p0[0] + (targetPt[0] - p0[0]) * 0.72 + (detRand(seed + 3) - 0.5) * 45, p0[1] + (targetPt[1] - p0[1]) * 0.78 + (detRand(seed + 4) - 0.5) * 35];
  for (let s = 1; s <= steps; s++) {
    const [cx, cy] = cubicPoint(p0, p1, p2, targetPt, s / steps);
    await page.mouse.move(cx, cy);
    if (frameMs > 0) await page.waitForTimeout(frameMs);
  }
  return targetPt;
}

async function targetPointOffCenter(locator, seed, offsetRangePx = 12) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  const dx = (detRand(seed + 11) - 0.5) * 2 * offsetRangePx;
  const dy = (detRand(seed + 13) - 0.5) * 2 * Math.min(10, offsetRangePx * 0.75);
  // Ensure at least >= 5px offset when offsetRangePx >= 5
  const norm = Math.hypot(dx, dy);
  let fx = dx, fy = dy;
  if (offsetRangePx >= 6 && norm < 5.5) {
    fx = (dx >= 0 ? 1 : -1) * 7.5;
  }
  return [
    Math.max(box.x + 6, Math.min(box.x + box.width - 6, box.x + box.width * 0.5 + fx)),
    Math.max(box.y + 4, Math.min(box.y + box.height - 4, box.y + box.height * 0.5 + fy)),
  ];
}

async function typeAuthenticKoreanIme(page, cdp, text, seed) {
  await page.locator('#txt-ans').focus();
  let stepSeed = seed * 101;
  for (const ch of text) {
    stepSeed++;
    const stages = hangulComposingStages(ch);
    if (stages && stages.length >= 2) {
      for (let i = 0; i < stages.length - 1; i++) {
        await cdp.send('Input.imeSetComposition', { text: stages[i], selectionStart: stages[i].length, selectionEnd: stages[i].length });
        await page.waitForTimeout(18 + Math.round(detRand(stepSeed + i * 7) * 24));
      }
      await cdp.send('Input.imeSetComposition', { text: stages[stages.length - 1], selectionStart: stages[stages.length - 1].length, selectionEnd: stages[stages.length - 1].length });
      await page.waitForTimeout(16 + Math.round(detRand(stepSeed + 51) * 22));
      await cdp.send('Input.insertText', { text: ch });
    } else {
      await page.keyboard.insertText(ch);
      await page.waitForTimeout(22 + Math.round(detRand(stepSeed + 71) * 28));
    }
  }
}

async function runSession(browser, cohort, sample, idx) {
  const isMobile = cohort === 'human_mobile_touch_kr_ime';
  const context = await browser.newContext({
    viewport: isMobile ? { width: 390, height: 844 } : { width: 1280, height: 840 },
    userAgent: isMobile
      ? 'Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'
      : 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    isMobile,
    hasTouch: isMobile,
  });
  await context.addInitScript((mob) => {
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'platform', { get: () => (mob ? 'Linux armv8l' : 'Win32') });
  }, isMobile);

  try {
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    await page.goto(FORM_URL);
    await page.click('#btn-start');

    let curPt = [220, 260];
    const baseSeed = 9721 + idx * 97 + cohort.length * 13;

    const screenChoices = [
      Math.max(0, Math.min(4, sample.q1 - 1)),
      Math.max(0, Math.min(4, sample.q2 - 1)),
      sample.q3,
      sample.q4,
      sample.q5,
    ];

    for (let s = 0; s < 5; s++) {
      const scSeed = baseSeed + s * 41;
      await page.waitForTimeout(logNormalMs(scSeed, 3150, 0.24, 1950, 4900));

      if (s < 3) {
        const lbl = page.locator('label').nth(screenChoices[s]);
        if (cohort === 'aside_ego_a11y_ref') {
          await lbl.click();
        } else if (cohort === 'cua_os_clipboard_inject') {
          const pt = await targetPointOffCenter(lbl, scSeed, 11);
          await page.mouse.move(pt[0], pt[1]);
          await page.mouse.click(pt[0], pt[1]);
        } else if (cohort === 'cua_hardened_bezier_char' || cohort === 'human_desktop_kr_ime') {
          const pt = await targetPointOffCenter(lbl, scSeed, 13);
          curPt = await moveCursor(page, curPt, pt, scSeed, cohort === 'human_desktop_kr_ime' ? 14 : 10, 12);
          await page.waitForTimeout(120 + Math.round(detRand(scSeed + 5) * 140));
          await page.mouse.click(pt[0], pt[1]);
        } else if (cohort === 'human_mobile_touch_kr_ime') {
          const pt = await targetPointOffCenter(lbl, scSeed, 11);
          await page.touchscreen.tap(pt[0], pt[1]);
        }
      } else {
        const txt = screenChoices[s];
        const ta = page.locator('#txt-ans');
        if (cohort === 'aside_ego_a11y_ref') {
          await ta.fill(txt);
        } else if (cohort === 'cua_os_clipboard_inject') {
          const pt = await targetPointOffCenter(ta, scSeed, 14);
          await page.mouse.click(pt[0], pt[1]);
          await page.keyboard.insertText(txt);
        } else if (cohort === 'cua_hardened_bezier_char') {
          const pt = await targetPointOffCenter(ta, scSeed, 14);
          curPt = await moveCursor(page, curPt, pt, scSeed, 10, 11);
          await page.waitForTimeout(130);
          await page.mouse.click(pt[0], pt[1]);
          for (const ch of txt) {
            await page.keyboard.insertText(ch);
            await page.waitForTimeout(35 + Math.round(detRand(scSeed + ch.charCodeAt(0)) * 35));
          }
        } else if (cohort === 'human_desktop_kr_ime') {
          const pt = await targetPointOffCenter(ta, scSeed, 16);
          curPt = await moveCursor(page, curPt, pt, scSeed, 12, 12);
          await page.waitForTimeout(140);
          await page.mouse.click(pt[0], pt[1]);
          await typeAuthenticKoreanIme(page, cdp, txt, scSeed);
        } else if (cohort === 'human_mobile_touch_kr_ime') {
          const pt = await targetPointOffCenter(ta, scSeed, 12);
          await page.touchscreen.tap(pt[0], pt[1]);
          await typeAuthenticKoreanIme(page, cdp, txt, scSeed);
        }
      }

      const nextBtn = page.locator('#btn-next');
      if (cohort === 'aside_ego_a11y_ref') {
        await nextBtn.click();
      } else if (cohort === 'cua_os_clipboard_inject') {
        const pt = await targetPointOffCenter(nextBtn, scSeed + 99, 10);
        await page.mouse.move(pt[0], pt[1]);
        await page.mouse.click(pt[0], pt[1]);
      } else if (cohort === 'cua_hardened_bezier_char' || cohort === 'human_desktop_kr_ime') {
        const pt = await targetPointOffCenter(nextBtn, scSeed + 99, 12);
        curPt = await moveCursor(page, curPt, pt, scSeed + 99, 10, 11);
        await page.waitForTimeout(115 + Math.round(detRand(scSeed + 9) * 110));
        await page.mouse.click(pt[0], pt[1]);
      } else if (cohort === 'human_mobile_touch_kr_ime') {
        const pt = await targetPointOffCenter(nextBtn, scSeed + 99, 11);
        await page.touchscreen.tap(pt[0], pt[1]);
      }
    }

    await page.locator('#telemetry-json').waitFor();
    const rawTele = JSON.parse(await page.locator('#telemetry-json').innerText());
    assert.equal(rawTele.q4_exact, sample.q4, `${cohort} idx=${idx} q4 mismatch: ${rawTele.q4_exact} vs ${sample.q4}`);
    assert.equal(rawTele.q5_exact, sample.q5, `${cohort} idx=${idx} q5 mismatch: ${rawTele.q5_exact} vs ${sample.q5}`);
    return {
      id: `tc-${cohort}-${String(idx + 1).padStart(2, '0')}`,
      cohort,
      source_id: sample.source_id,
      source_model: sample.source_model,
      ...rawTele,
    };
  } finally {
    await context.close();
  }
}

(async () => {
  const smoke = process.argv.includes('--smoke');
  const samples = loadAdversarialTexts();
  const cohorts = [
    'aside_ego_a11y_ref',
    'cua_os_clipboard_inject',
    'cua_hardened_bezier_char',
    'human_desktop_kr_ime',
    'human_mobile_touch_kr_ime',
  ];

  const tasks = [];
  for (const c of cohorts) {
    const lim = smoke ? 1 : samples.length;
    for (let i = 0; i < lim; i++) {
      tasks.push({ cohort: c, sample: samples[i], idx: i });
    }
  }

  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const results = [];
  const concurrency = smoke ? 5 : 10;

  try {
    for (let i = 0; i < tasks.length; i += concurrency) {
      const batch = tasks.slice(i, i + concurrency);
      const batchRes = await Promise.all(batch.map((t) => runSession(browser, t.cohort, t.sample, t.idx)));
      results.push(...batchRes);
    }

    if (smoke) {
      for (const r of results) {
        console.log(JSON.stringify({
          id: r.id,
          ptr: r.pointer_moves,
          touch: r.touch_session,
          hangul: r.hangul_cnt,
          comp_up: r.comp_updates,
          ime_bp: r.ime_comp_bp,
          hover_ms: r.hover_ms_med,
          cent_px: r.mean_centroid_px,
          sg2: r.sg2_token,
          flags: [r.ime_bypass_suspect, r.instant_click_suspect, r.centroid_lock_suspect],
        }));
      }
      return;
    }

    fs.writeFileSync(OUT_JSON, JSON.stringify(results, null, 2), 'utf8');
    console.log(JSON.stringify({ ok: true, sessions: results.length, out: OUT_JSON }));
  } finally {
    await browser.close();
  }
})();
