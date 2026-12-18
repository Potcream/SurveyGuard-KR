'use strict';

const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');

function loadPlaywright() {
  const envPaths = process.env.NODE_PATH ? process.env.NODE_PATH.split(path.delimiter).filter(Boolean) : [];
  const candidates = [process.cwd(), __dirname, path.resolve(__dirname, '..'), ...envPaths];
  const resolved = require.resolve('playwright', { paths: candidates });
  return require(resolved);
}

const ROOT_DIR = path.resolve(__dirname, '..');
const HARNESS_URL = pathToFileURL(path.join(ROOT_DIR, 'toolkit', 'ime-harness.html')).href;
const OUT_CSV = path.join(ROOT_DIR, 'detector', 'kbd_layout_cdp_probe.csv');

async function sendKeyDownUp(cdp, key, vk) {
  await cdp.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, key });
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, key });
}

async function runAndroidImeSequence(page, cdp, segments, backspacesAfterFirst = 0) {
  await page.locator('#task-input').tap();
  let committed = '';
  for (let idx = 0; idx < segments.length; idx++) {
    const seg = segments[idx];
    for (const step of seg.steps) {
      await sendKeyDownUp(cdp, 'Process', 229);
      await cdp.send('Input.imeSetComposition', { text: step, selectionStart: step.length, selectionEnd: step.length });
    }
    await cdp.send('Input.insertText', { text: seg.commit });
    committed += seg.commit;

    if (idx === 0 && backspacesAfterFirst > 0) {
      for (let b = 0; b < backspacesAfterFirst; b++) {
        await sendKeyDownUp(cdp, 'Backspace', 8);
        committed = committed.slice(0, -1);
        await page.evaluate((val) => {
          const ta = document.getElementById('task-input');
          ta.value = val;
        }, committed);
      }
      // Re-compose corrected syllables
      for (const reSeg of seg.recompose || []) {
        for (const step of reSeg.steps) {
          await sendKeyDownUp(cdp, 'Process', 229);
          await cdp.send('Input.imeSetComposition', { text: step, selectionStart: step.length, selectionEnd: step.length });
        }
        await cdp.send('Input.insertText', { text: reSeg.commit });
        committed += reSeg.commit;
      }
    }
  }
}

async function runIosJamoSequence(page, cdp, phrase, tapsPerSyllable) {
  await page.locator('#task-input').tap();
  for (const ch of phrase) {
    const code = ch.charCodeAt(0);
    const taps = (code >= 0xac00 && code <= 0xd7a3) ? tapsPerSyllable : 1;
    for (let k = 0; k < taps; k++) {
      await sendKeyDownUp(cdp, 'Process', 229);
    }
    await cdp.send('Input.insertText', { text: ch });
  }
}

async function runScenario(browser, spec) {
  const ctx = await browser.newContext({
    viewport: spec.os === 'ios' ? { width: 390, height: 844 } : { width: 360, height: 740 },
    userAgent: spec.os === 'ios'
      ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'
      : 'Mozilla/5.0 (Linux; Android 15; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
    isMobile: true,
    hasTouch: true,
  });
  const plat = spec.os === 'ios' ? 'iPhone' : 'Linux armv8l';
  await ctx.addInitScript((p) => {
    Object.defineProperty(navigator, 'platform', { get: () => p });
  }, plat);

  const page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  const requests = [];
  page.on('request', (r) => {
    if (!r.url().startsWith('file:') && !r.url().startsWith('blob:')) requests.push(r.url());
  });

  await page.goto(HARNESS_URL);
  await page.selectOption('#sel-os', spec.os === 'ios' ? 'iOS' : 'Android');
  await page.selectOption('#sel-layout', spec.layoutLabel);
  await page.locator('#chk-consent').tap();
  await page.locator('#btn-start').tap();

  if (spec.os === 'ios') {
    await runIosJamoSequence(page, cdp, spec.phrase, spec.tapsPerSyllable);
  } else {
    await runAndroidImeSequence(page, cdp, spec.segments, spec.backspaces || 0);
  }

  await page.locator('#btn-next').tap();
  await page.locator('#chk-skip-voice').tap();
  await page.locator('#btn-next').tap();
  await page.locator('#task-input').fill('도서관 열람실 좌석 간격이 넓고 조용해서 편리함');
  await page.locator('#btn-next').tap();
  for (let k = 0; k < 3; k++) {
    await page.locator('label.opt').first().tap();
    await page.locator('#btn-next').tap();
  }
  await page.locator('#session-sg2-token').waitFor();
  const csv = await page.locator('#harness-csv-preview').inputValue();
  assert.deepEqual(requests, [], `External network request detected: ${requests}`);
  assert(!csv.includes('자주먹어요') && !csv.includes('좋네요'), 'Raw text leaked into CSV');
  await ctx.close();

  const lines = csv.trim().split(/\r?\n/);
  const headers = lines[0].split(',');
  const vals = lines[1].split(',');
  const r = Object.fromEntries(headers.map((h, i) => [h, vals[i]]));

  const lCnt = Number(r.t1_hangul_cnt);
  const cs = Number(r.t1_comp_start);
  const cu = Number(r.t1_comp_update);
  const ce = Number(r.t1_comp_end);
  const cuBp = Number(r.t1_ime_comp_bp);
  const kd = Number(r.t1_keydown_total);
  const kdBp = Number(r.t1_keydown_per_syl_bp);
  const inp = Number(r.t1_input_events);

  return {
    scenario_id: spec.id,
    data_origin: 'synthetic_edge_cdp_ime_harness',
    platform_bucket: r.platform_bucket,
    layout_simulated: spec.layoutId,
    editing_regime: spec.regime,
    hangul_cnt: lCnt,
    comp_start: cs,
    comp_update: cu,
    comp_end: ce,
    ime_comp_bp: cuBp,
    keydown_total: kd,
    keydown_per_syl_bp: kdBp,
    input_events: inp,
    cu_per_cs: cs > 0 ? (cu / cs).toFixed(3) : '0.000',
    cu_per_kd: kd > 0 ? (cu / kd).toFixed(3) : '0.000',
    inp_per_cu: cu > 0 ? (inp / cu).toFixed(3) : '0.000',
  };
}

// 4-syllable clean core: "오늘날씨" (L=4)
const SEG_2B_CLEAN = [
  { steps: ['ㅇ', '오', '온', '오느', '오늘'], commit: '오늘' },
  { steps: ['ㄴ', '나', '날', '날ㅆ', '날씨'], commit: '날씨' },
];
const SEG_2B_LIGHT_EDIT = [
  {
    steps: ['ㅇ', '오', '온', '오느', '오늘'],
    commit: '오늘',
    recompose: [{ steps: ['ㅇ', '오', '온', '오느', '오늘'], commit: '오늘' }],
  },
  { steps: ['ㄴ', '나', '날', '날ㅆ', '날씨'], commit: '날씨' },
];
const SEG_2B_MODERATE_REEDIT = [
  {
    steps: ['ㅇ', '오', '온', '오느', '오늘'],
    commit: '오늘',
    recompose: [
      { steps: ['ㅇ', '오', '온'], commit: '온' },
      { steps: ['ㅇ', '오', '온', '오느', '오늘'], commit: '오늘' },
    ],
  },
  { steps: ['ㄴ', '나', '날', '날ㅆ', '날씨'], commit: '날씨' },
  { steps: ['ㅈ', '조', '좋', '좋아', '좋아ㅇ', '좋아요'], commit: '좋아요' },
];

// Cheonjiin steps for "오늘날씨" (ㅇ=1, ㅗ=ㆍ+ㅡ=2, ㄴ=1, ㅡ=1, ㄹ=3 -> 8; ㄴ=1, ㅏ=ㅣ+ㆍ=2, ㄹ=3, ㅆ=2, ㅣ=1 -> 9)
const SEG_CJI_CLEAN = [
  { steps: ['ㅇ', 'ㆍ', '오', '온', '오느', '오느ㄴ', '오느ㄷ', '오늘'], commit: '오늘' },
  { steps: ['ㄴ', '니', '나', '난', '날', '나ㄹ', '날ㅅ', '날ㅆ', '날씨'], commit: '날씨' },
];
const SEG_CJI_LIGHT_EDIT = [
  {
    steps: ['ㅇ', 'ㆍ', '오', '온', '오느', '오느ㄴ', '오느ㄷ', '오늘'],
    commit: '오늘',
    recompose: [{ steps: ['ㅇ', 'ㆍ', '오', '온', '오느', '오느ㄴ', '오느ㄷ', '오늘'], commit: '오늘' }],
  },
  { steps: ['ㄴ', '니', '나', '난', '날', '나ㄹ', '날ㅅ', '날ㅆ', '날씨'], commit: '날씨' },
];

(async () => {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const specs = [
      { id: 'cdp_android_2b_zero_error', os: 'android', layoutLabel: '2벌식', layoutId: '2beolsik_qwerty', regime: 'zero_error', segments: SEG_2B_CLEAN, backspaces: 0 },
      { id: 'cdp_android_2b_light_edit', os: 'android', layoutLabel: '2벌식', layoutId: '2beolsik_qwerty', regime: 'light_edit', segments: SEG_2B_LIGHT_EDIT, backspaces: 2 },
      { id: 'cdp_android_2b_moderate_reedit', os: 'android', layoutLabel: '2벌식', layoutId: '2beolsik_qwerty', regime: 'moderate_reedit', segments: SEG_2B_MODERATE_REEDIT, backspaces: 2 },
      { id: 'cdp_android_cji_zero_error', os: 'android', layoutLabel: '천지인', layoutId: 'cheonjiin', regime: 'zero_error', segments: SEG_CJI_CLEAN, backspaces: 0 },
      { id: 'cdp_android_cji_light_edit', os: 'android', layoutLabel: '천지인', layoutId: 'cheonjiin', regime: 'light_edit', segments: SEG_CJI_LIGHT_EDIT, backspaces: 2 },
      { id: 'cdp_ios_2b_zero_error', os: 'ios', layoutLabel: '2벌식', layoutId: '2beolsik_qwerty', regime: 'zero_error', phrase: '오늘날씨', tapsPerSyllable: 3 },
      { id: 'cdp_ios_cji_zero_error', os: 'ios', layoutLabel: '천지인', layoutId: 'cheonjiin', regime: 'zero_error', phrase: '오늘날씨', tapsPerSyllable: 4 },
    ];
    const rows = [];
    for (const s of specs) {
      rows.push(await runScenario(browser, s));
    }
    const cols = Object.keys(rows[0]);
    const csvLines = [cols.join(','), ...rows.map((r) => cols.map((c) => String(r[c])).join(','))];
    fs.writeFileSync(OUT_CSV, '\uFEFF' + csvLines.join('\n') + '\n', 'utf8');
    console.log(JSON.stringify({ ok: true, out_csv: 'detector/kbd_layout_cdp_probe.csv', rows }, null, 2));
  } finally {
    await browser.close();
  }
})();
