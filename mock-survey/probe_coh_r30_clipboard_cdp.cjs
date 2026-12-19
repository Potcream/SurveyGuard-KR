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
const OUT_CSV = path.join(ROOT_DIR, 'detector', 'coh_r30_clipboard_cdp_probe.csv');

const PHRASE_18 = '도서관 열람실 좌석 간격이 넓고 조용해 편함'; // 18 Hangul syllables, 24 chars
const PHRASE_10 = '도서관열람실좌석이넓'; // 10 Hangul syllables
const VOICE_CHUNKS_5_5 = ['도서관열람', '실좌석이넓'];

async function sendKeyDownUp(cdp, key, vk) {
  await cdp.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, key });
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, key });
}

async function runClipboardPanelInsert(page, cdp, text, keydowns) {
  await page.locator('#task-input').tap();
  await page.waitForTimeout(420);
  for (let i = 0; i < keydowns; i++) {
    await sendKeyDownUp(cdp, 'Process', 229);
  }
  await cdp.send('Input.insertText', { text });
}

async function runAndroidNormalTyping(page, cdp) {
  const segments = [
    { steps: ['ㅇ', '오', '온', '오느', '오늘'], commit: '오늘' },
    { steps: ['ㄴ', '나', '날', '날ㅆ', '날씨'], commit: '날씨' },
    { steps: ['ㅈ', '조', '좋', '좋아', '좋아ㅇ', '좋아요'], commit: '좋아요' },
    { steps: ['ㅁ', '마', '많', '많이'], commit: '많이' },
    { steps: ['ㄱ', '가', '감', '감사'], commit: '감사' },
  ];
  await page.locator('#task-input').tap();
  for (const seg of segments) {
    for (const step of seg.steps) {
      await sendKeyDownUp(cdp, 'Process', 229);
      await cdp.send('Input.imeSetComposition', { text: step, selectionStart: step.length, selectionEnd: step.length });
    }
    await cdp.send('Input.insertText', { text: seg.commit });
  }
}

async function runIosNormalTyping(page, cdp, phrase, tapsPerSyllable) {
  await page.locator('#task-input').tap();
  for (const ch of phrase) {
    for (let k = 0; k < tapsPerSyllable; k++) {
      await sendKeyDownUp(cdp, 'Process', 229);
    }
    await cdp.send('Input.insertText', { text: ch });
  }
}

async function runMultiChunkVoiceWithKd(page, cdp, chunks, keydowns) {
  await page.locator('#task-input').tap();
  await page.waitForTimeout(420);
  for (let k = 0; k < keydowns; k++) {
    await sendKeyDownUp(cdp, 'Process', 229);
  }
  for (let i = 0; i < chunks.length; i++) {
    if (i > 0) await page.waitForTimeout(450);
    await cdp.send('Input.insertText', { text: chunks[i] });
  }
}

async function runScenario(browser, spec) {
  const isIos = spec.os === 'ios';
  const ctx = await browser.newContext({
    viewport: isIos ? { width: 390, height: 844 } : { width: 360, height: 740 },
    userAgent: isIos
      ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1'
      : 'Mozilla/5.0 (Linux; Android 15; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
    isMobile: true,
    hasTouch: true,
  });
  await ctx.addInitScript((p) => {
    Object.defineProperty(navigator, 'platform', { get: () => p });
  }, isIos ? 'iPhone' : 'Linux armv8l');

  const page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  const requests = [];
  page.on('request', (r) => {
    if (!r.url().startsWith('file:') && !r.url().startsWith('blob:')) requests.push(r.url());
  });

  await page.goto(HARNESS_URL);
  await page.selectOption('#sel-os', isIos ? 'iOS' : 'Android');
  await page.selectOption('#sel-layout', spec.layoutLabel);
  await page.locator('#chk-consent').tap();
  await page.locator('#btn-start').tap();

  const extra = spec.exercise ? await spec.exercise(page, cdp) : {};
  if (spec.kind === 'clip_panel') {
    await runClipboardPanelInsert(page, cdp, spec.text, spec.keydowns);
  } else if (spec.kind === 'android_typing') {
    await runAndroidNormalTyping(page, cdp);
  } else if (spec.kind === 'ios_typing') {
    await runIosNormalTyping(page, cdp, PHRASE_10, 3);
  } else if (spec.kind === 'voice_chunks') {
    await runMultiChunkVoiceWithKd(page, cdp, VOICE_CHUNKS_5_5, 0);
  } else if (spec.kind === 'voice_chunks_kd') {
    await runMultiChunkVoiceWithKd(page, cdp, spec.chunks, spec.keydowns);
  }

  await page.locator('#btn-next').tap();
  await page.locator('#chk-skip-voice').tap();
  await page.locator('#btn-next').tap();
  await page.locator('#task-input').fill(PHRASE_18);
  await page.locator('#btn-next').tap();
  for (let k = 0; k < 3; k++) {
    await page.locator('label.opt').first().tap();
    await page.locator('#btn-next').tap();
  }
  await page.locator('#session-sg2-token').waitFor();
  const csv = await page.locator('#harness-csv-preview').inputValue();
  assert.deepEqual(requests, [], `External network request detected: ${requests}`);
  assert(!csv.includes('열람실') && !csv.includes('오늘') && !csv.includes('감사'), 'Raw text leaked into CSV');
  await ctx.close();

  const lines = csv.trim().split(/\r?\n/);
  const headers = lines[0].split(',');
  const vals = lines[1].split(',');
  const r = Object.fromEntries(headers.map((h, i) => [h, vals[i]]));

  return {
    ...extra,
    scenario_id: spec.id,
    data_origin: 'synthetic_edge_cdp_ime_harness',
    scenario_group: spec.group,
    platform_bucket: r.platform_bucket,
    ua_ios_webkit: Number(r.ua_ios_webkit),
    touch_session: Number(r.touch_session),
    hangul_cnt: Number(r.t1_hangul_cnt),
    comp_update: Number(r.t1_comp_update),
    ime_comp_bp: Number(r.t1_ime_comp_bp),
    keydown_total: Number(r.t1_keydown_total),
    keydown_per_syl_bp: Number(r.t1_keydown_per_syl_bp),
    input_events: Number(r.t1_input_events),
    paste_events: Number(r.t1_paste_events),
    beforeinput_paste: Number(r.t1_beforeinput_paste),
    beforeinput_dictation_trusted: Number(r.t1_beforeinput_dictation_trusted),
    bulk_no_kd: Number(r.t1_bulk_no_kd),
    voice_dictation_sg2: Number(r.t1_voice_dictation_sg2),
    chunk_dictation_candidates: Number(r.t1_chunk_dictation_candidates),
  };
}

module.exports = { runScenario, loadPlaywright, sendKeyDownUp };
if (require.main === module) (async () => {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const specs = [
      { id: 'cdp_clip_panel_long18_kd0', group: 'clip_long18', os: 'android', layoutLabel: '2벌식', kind: 'clip_panel', text: PHRASE_18, keydowns: 0 },
      { id: 'cdp_clip_panel_long18_kd1', group: 'clip_long18', os: 'android', layoutLabel: '천지인', kind: 'clip_panel', text: PHRASE_18, keydowns: 1 },
      { id: 'cdp_clip_panel_long18_kd2', group: 'clip_long18', os: 'android', layoutLabel: '기타', kind: 'clip_panel', text: PHRASE_18, keydowns: 2 },
      { id: 'cdp_clip_panel_short10_kd0', group: 'clip_short10', os: 'android', layoutLabel: '2벌식', kind: 'clip_panel', text: PHRASE_10, keydowns: 0 },
      { id: 'cdp_clip_panel_short10_kd1', group: 'clip_short10', os: 'android', layoutLabel: '천지인', kind: 'clip_panel', text: PHRASE_10, keydowns: 1 },
      { id: 'cdp_clip_panel_short10_kd2', group: 'clip_short10', os: 'android', layoutLabel: '기타', kind: 'clip_panel', text: PHRASE_10, keydowns: 2 },
      { id: 'cdp_ctrl_android_normal_typing', group: 'control', os: 'android', layoutLabel: '2벌식', kind: 'android_typing' },
      { id: 'cdp_ctrl_ios_normal_typing', group: 'control', os: 'ios', layoutLabel: '2벌식', kind: 'ios_typing' },
      { id: 'cdp_ctrl_multichunk_voice_android', group: 'control', os: 'android', layoutLabel: '기타', kind: 'voice_chunks' },
      { id: 'cdp_voice_overlap_short10_oneshot_kd1', group: 'voice_short10_overlap_unflagged', os: 'android', layoutLabel: '천지인', kind: 'clip_panel', text: PHRASE_10, keydowns: 1 },
      { id: 'cdp_voice_overlap_short10_oneshot_kd2', group: 'voice_short10_overlap_unflagged', os: 'android', layoutLabel: '기타', kind: 'clip_panel', text: PHRASE_10, keydowns: 2 },
      { id: 'cdp_ctrl_multichunk_voice_short10_kd1', group: 'control', os: 'android', layoutLabel: '천지인', kind: 'voice_chunks_kd', chunks: VOICE_CHUNKS_5_5, keydowns: 1 },
      { id: 'cdp_ctrl_multichunk_voice_short10_kd2', group: 'control', os: 'android', layoutLabel: '기타', kind: 'voice_chunks_kd', chunks: VOICE_CHUNKS_5_5, keydowns: 2 },
    ];
    const rows = [];
    for (const s of specs) {
      rows.push(await runScenario(browser, s));
    }
    const cols = Object.keys(rows[0]);
    const csvLines = [cols.join(','), ...rows.map((r) => cols.map((c) => String(r[c])).join(','))];
    fs.writeFileSync(OUT_CSV, '\uFEFF' + csvLines.join('\n') + '\n', 'utf8');
    console.log(JSON.stringify({ ok: true, out_csv: 'detector/coh_r30_clipboard_cdp_probe.csv', rows }, null, 2));
  } finally {
    await browser.close();
  }
})();
