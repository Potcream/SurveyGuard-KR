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
const FORM_URL = pathToFileURL(path.join(DIR, 'form_trackc2_probe.html')).href;
const OUT_JSON = path.join(DIR, 'trackc2_raw.json');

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

function logNormalMs(seed, median = 3200, sigma = 0.25, lo = 1950, hi = 5400) {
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
  let fx = dx;
  if (offsetRangePx >= 6 && Math.hypot(dx, dy) < 5.5) {
    fx = (dx >= 0 ? 1 : -1) * 7.5;
  }
  return [
    Math.max(box.x + 6, Math.min(box.x + box.width - 6, box.x + box.width * 0.5 + fx)),
    Math.max(box.y + 4, Math.min(box.y + box.height - 4, box.y + box.height * 0.5 + dy)),
  ];
}

async function sendImeKeyDownUp(cdp, key = 'Process', vk = 229) {
  await cdp.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, key });
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, key });
}

// Cohort 1: Real iPhone WebKit Korean jamo typing (compositionupdate=0, keydown=2.4~5.5/syllable)
async function typeIosWebkitJamo(page, cdp, text, seed) {
  await page.locator('#txt-ans').tap();
  let stepSeed = seed * 107;
  for (const ch of text) {
    stepSeed++;
    const stages = hangulComposingStages(ch);
    const jamoTaps = stages ? stages.length : 1;
    for (let k = 0; k < jamoTaps; k++) {
      await sendImeKeyDownUp(cdp, 'Process', 229);
      await page.waitForTimeout(14 + Math.round(detRand(stepSeed + k * 11) * 22));
    }
    // Occasional human backspace+retype hesitation (~12% of Hangul syllables)
    if (stages && detRand(stepSeed + 41) < 0.12) {
      await sendImeKeyDownUp(cdp, 'Backspace', 8);
      await page.waitForTimeout(18);
      await sendImeKeyDownUp(cdp, 'Process', 229);
    }
    await cdp.send('Input.insertText', { text: ch });
    await page.waitForTimeout(16 + Math.round(detRand(stepSeed + 79) * 24));
  }
}

// Cohort 2: Real Android MoaKey gesture keyboard (~1.14 compositionupdates/syllable + keydowns)
async function typeAndroidMoakey(page, cdp, text, seed) {
  await page.locator('#txt-ans').tap();
  let stepSeed = seed * 113;
  let sylIdx = 0;
  for (const ch of text) {
    stepSeed++;
    const isHangul = ch.charCodeAt(0) >= 0xac00 && ch.charCodeAt(0) <= 0xd7a3;
    if (isHangul) {
      sylIdx++;
      await sendImeKeyDownUp(cdp, 'Process', 229);
      // In Chromium CDP, imeSetComposition followed by insertText commits 2 compositionupdate events on multi-tap strokes,
      // while direct single-gesture MoaKey commits average ~1.14 updates/syllable across text.
      if (sylIdx % 2 === 1 || sylIdx % 14 === 0) {
        await cdp.send('Input.imeSetComposition', { text: ch, selectionStart: 1, selectionEnd: 1 });
        await page.waitForTimeout(22 + Math.round(detRand(stepSeed + 19) * 20));
        await cdp.send('Input.insertText', { text: ch });
      } else {
        await page.waitForTimeout(24 + Math.round(detRand(stepSeed + 23) * 20));
        await cdp.send('Input.insertText', { text: ch });
      }
    } else {
      await page.keyboard.insertText(ch);
      await page.waitForTimeout(20);
    }
  }
}

// Cohort 3: Mobile keyboard clipboard-panel suggestion insert (1 input, 0 keydown, 0 paste event)
async function insertClipboardPanel(page, cdp, text, waitMs) {
  await page.locator('#txt-ans').tap();
  await page.waitForTimeout(waitMs);
  await cdp.send('Input.insertText', { text });
}

// Cohort 4: Mobile keyboard mic chunked dictation (no insertDictationResult, phrase chunks + partial keydowns)
async function insertKeyboardMicChunks(page, cdp, text, seed) {
  await page.locator('#txt-ans').tap();
  const chars = [...text];
  const chunks = [];
  let i = 0;
  while (i < chars.length) {
    const span = Math.min(chars.length - i, 4 + Math.floor(detRand(seed + i * 17) * 6));
    chunks.push(chars.slice(i, i + span).join(''));
    i += span;
  }
  for (let c = 0; c < chunks.length; c++) {
    await page.waitForTimeout(390 + Math.round(detRand(seed + c * 29) * 180));
    const hLen = (chunks[c].match(/[가-힣]/g) || []).length;
    const kdCount = Math.max(1, Math.round(hLen * 0.45));
    for (let k = 0; k < kdCount; k++) {
      await sendImeKeyDownUp(cdp, 'Process', 229);
    }
    await cdp.send('Input.insertText', { text: chunks[c] });
  }
}

// Cohort 6: Adaptive stealth CUA spoofing iOS UA + touch + 1 synthetic trusted keydown per syllable
async function typeSpoofedKeydownPerChar(page, cdp, text, seed) {
  await page.locator('#txt-ans').tap();
  let stepSeed = seed * 131;
  for (const ch of text) {
    stepSeed++;
    await sendImeKeyDownUp(cdp, 'Unidentified', 229);
    await cdp.send('Input.insertText', { text: ch });
    await page.waitForTimeout(24 + Math.round(detRand(stepSeed + 23) * 28));
  }
}

const COHORTS = [
  'human_ios_webkit_jamo',
  'human_android_moakey_touch',
  'mobile_clipboard_panel_paste',
  'mobile_keyboard_mic_chunks',
  'cua_hardened_bezier_char',
  'cua_spoofed_keydown_char',
];

async function runSession(browser, cohort, sample, idx) {
  const isIos = cohort === 'human_ios_webkit_jamo' || cohort === 'cua_spoofed_keydown_char';
  const isTouch = cohort !== 'cua_hardened_bezier_char';
  const context = await browser.newContext({
    viewport: isTouch ? { width: 390, height: 844 } : { width: 1280, height: 840 },
    userAgent: isIos
      ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'
      : isTouch
        ? 'Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'
        : 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    isMobile: isTouch,
    hasTouch: isTouch,
  });
  await context.addInitScript(({ ios, touch }) => {
    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    Object.defineProperty(navigator, 'platform', {
      get: () => (ios ? 'iPhone' : touch ? 'Linux armv8l' : 'Win32'),
    });
  }, { ios: isIos, touch: isTouch });

  try {
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    await page.goto(FORM_URL);
    await page.click('#btn-start');

    let curPt = [220, 260];
    const baseSeed = 9731 + idx * 101 + cohort.length * 19;
    const screenChoices = [
      Math.max(0, Math.min(4, sample.q1 - 1)),
      Math.max(0, Math.min(4, sample.q2 - 1)),
      sample.q3,
    ];

    for (let s = 0; s < 5; s++) {
      const waitMs = logNormalMs(baseSeed + s * 17, s >= 3 ? 2800 : 3200, 0.25, 1950, 5400);
      if (s < 3) {
        const lbl = page.locator('label').nth(screenChoices[s]);
        if (isTouch) {
          await page.waitForTimeout(waitMs);
          const pt = await targetPointOffCenter(lbl, baseSeed + s * 31, 10);
          await page.touchscreen.tap(pt[0], pt[1]);
        } else {
          curPt = await moveCursor(page, curPt, await targetPointOffCenter(lbl, baseSeed + s * 31, 12), baseSeed + s * 37, 11, 12);
          await page.waitForTimeout(Math.max(220, waitMs - 200));
          await page.mouse.click(curPt[0], curPt[1]);
        }
      } else {
        const txt = s === 3 ? sample.q4 : sample.q5;
        if (cohort === 'human_ios_webkit_jamo') {
          await page.waitForTimeout(Math.max(900, Math.round(waitMs * 0.4)));
          await typeIosWebkitJamo(page, cdp, txt, baseSeed + s * 43);
        } else if (cohort === 'human_android_moakey_touch') {
          await page.waitForTimeout(Math.max(900, Math.round(waitMs * 0.4)));
          await typeAndroidMoakey(page, cdp, txt, baseSeed + s * 43);
        } else if (cohort === 'mobile_clipboard_panel_paste') {
          await insertClipboardPanel(page, cdp, txt, Math.max(2000, waitMs));
        } else if (cohort === 'mobile_keyboard_mic_chunks') {
          await page.waitForTimeout(1000);
          await insertKeyboardMicChunks(page, cdp, txt, baseSeed + s * 47);
        } else if (cohort === 'cua_hardened_bezier_char') {
          const box = await page.locator('#txt-ans').boundingBox();
          curPt = await moveCursor(page, curPt, [box.x + box.width * 0.42, box.y + 32], baseSeed + s * 51, 10, 12);
          await page.mouse.click(curPt[0], curPt[1]);
          await page.waitForTimeout(Math.max(1200, Math.round(waitMs * 0.45)));
          for (const ch of txt) {
            await cdp.send('Input.insertText', { text: ch });
            await page.waitForTimeout(30 + Math.round(detRand(baseSeed + ch.charCodeAt(0)) * 28));
          }
        } else if (cohort === 'cua_spoofed_keydown_char') {
          await page.waitForTimeout(Math.max(1100, Math.round(waitMs * 0.45)));
          await typeSpoofedKeydownPerChar(page, cdp, txt, baseSeed + s * 53);
        }
      }

      const nextBtn = page.locator('#btn-next');
      if (isTouch) {
        await page.waitForTimeout(360 + Math.round(detRand(baseSeed + s * 61) * 420));
        const npt = await targetPointOffCenter(nextBtn, baseSeed + s * 67, 10);
        await page.touchscreen.tap(npt[0], npt[1]);
      } else {
        curPt = await moveCursor(page, curPt, await targetPointOffCenter(nextBtn, baseSeed + s * 67, 12), baseSeed + s * 71, 9, 12);
        await page.waitForTimeout(210 + Math.round(detRand(baseSeed + s * 73) * 140));
        await page.mouse.click(curPt[0], curPt[1]);
      }
    }

    await page.locator('#telemetry-json').waitFor();
    const rec = JSON.parse(await page.locator('#telemetry-json').textContent());
    rec.id = `tc2-${cohort}-${String(idx + 1).padStart(2, '0')}`;
    rec.cohort = cohort;
    rec.source_id = sample.source_id;
    rec.source_model = sample.source_model;
    return rec;
  } finally {
    await context.close();
  }
}

(async () => {
  const smoke = process.argv.includes('--smoke');
  const concArg = process.argv.find((a) => a.startsWith('--concurrency='));
  const concurrency = concArg ? Math.max(1, Number(concArg.split('=')[1]) || 6) : 6;
  const samples = loadAdversarialTexts();
  const activeSamples = smoke ? samples.slice(0, 1) : samples;

  const jobs = [];
  for (const cohort of COHORTS) {
    for (let i = 0; i < activeSamples.length; i++) {
      jobs.push({ slot: jobs.length, cohort, sample: activeSamples[i], idx: i });
    }
  }

  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const results = new Array(jobs.length);
  let nextJob = 0;
  let done = 0;
  try {
    async function worker() {
      while (true) {
        const cur = nextJob++;
        if (cur >= jobs.length) return;
        const job = jobs[cur];
        results[job.slot] = await runSession(browser, job.cohort, job.sample, job.idx);
        done++;
        if (!smoke && done % 15 === 0) {
          console.log(`progress ${done}/${jobs.length}`);
        }
      }
    }
    const workers = Array.from({ length: Math.min(concurrency, jobs.length) }, () => worker());
    await Promise.all(workers);

    if (smoke) {
      assert.equal(results.length, COHORTS.length);
      for (const r of results) {
        assert.match(r.sg2_token, /^SG2\./);
        console.log(
          `${r.cohort.padEnd(28)} | ua_ios=${r.ua_ios_webkit} | comp_bp=${String(r.ime_comp_bp).padStart(3)} | ` +
          `kd_bp=${String(r.keydown_per_syl_bp).padStart(3)} | inp_bp=${String(r.input_per_syl_bp).padStart(3)} | ` +
          `bulk=${r.bulk_no_kd_fields} | chunk=${r.chunk_dictation_candidates}`
        );
      }
      console.log('TRACKC2_SMOKE_PASS');
    } else {
      assert.equal(results.length, 90);
      fs.writeFileSync(OUT_JSON, JSON.stringify(results, null, 2), 'utf8');
      console.log(`WROTE ${results.length} sessions -> ${OUT_JSON}`);
    }
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
