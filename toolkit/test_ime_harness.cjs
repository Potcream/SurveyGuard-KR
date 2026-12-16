'use strict';

const fs = require('node:fs');
const os = require('node:os');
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

const TOOLKIT_DIR = __dirname;
const HARNESS_URL = pathToFileURL(path.join(TOOLKIT_DIR, 'ime-harness.html')).href;
const CLI_PY = path.join(TOOLKIT_DIR, 'surveyguard_cli.py');
const ANALYZE_PY = path.join(TOOLKIT_DIR, 'analyze_ime_harness.py');

async function sendImeKeyDownUp(cdp, key = 'Process', vk = 229) {
  await cdp.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, key });
  await cdp.send('Input.dispatchKeyEvent', { type: 'keyUp', windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, key });
}

async function typeIosJamoPhrase(page, cdp, phrase) {
  await page.locator('#task-input').tap();
  for (const ch of phrase) {
    const code = ch.charCodeAt(0);
    const taps = (code >= 0xac00 && code <= 0xd7a3) ? 3 : 1;
    for (let k = 0; k < taps; k++) {
      await sendImeKeyDownUp(cdp, 'Process', 229);
      await page.waitForTimeout(8);
    }
    await cdp.send('Input.insertText', { text: ch });
  }
}

(async () => {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'sg_ime_harness_'));

  const secretT1 = '비밀원문절대저장금지테스트';
  const secretT2 = '음성원문노출금지테스트확인';
  const secretT2PartA = '음성원문';
  const secretT2PartB = '노출금지테스트확인';
  const secretT3 = '도서관 열람실 좌석 간격이 넓고 조용해서 편리함 붙여넣기보안검증';
  const secretUaTag = 'SecretRawUaToken999';

  try {
    // Scenario A: iOS WebKit jamo T1 + trusted delayed speech T2 + clipboard-panel paste=0 T3 + touch T4
    const ctx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      userAgent: `Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) ${secretUaTag} AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1`,
      isMobile: true,
      hasTouch: true,
    });
    await ctx.addInitScript(() => {
      Object.defineProperty(navigator, 'platform', { get: () => 'iPhone' });
    });

    const page = await ctx.newPage();
    const cdp = await ctx.newCDPSession(page);
    const errors = [];
    const requests = [];
    page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push(`console.error: ${msg.text()}`);
    });
    page.on('request', (r) => {
      if (!r.url().startsWith('file:') && !r.url().startsWith('blob:')) {
        requests.push(r.url());
      }
    });

    await page.goto(HARNESS_URL);
    await page.selectOption('#sel-os', 'iOS');
    await page.selectOption('#sel-layout', '나랏글');
    await page.selectOption('#sel-voice-src', 'iOS키보드마이크');
    await page.locator('#chk-consent').tap();
    await page.locator('#btn-start').tap();

    // T1: Natural iOS jamo typing (comp=0, keydown>=300bp)
    await typeIosJamoPhrase(page, cdp, secretT1);
    await page.locator('#btn-next').tap();

    // T2: Multi-chunk trusted delayed speech phrases (>=350ms focus & inter-chunk delay, keydown=0, no bulk single-shot)
    await page.locator('#task-input').tap();
    await page.waitForTimeout(420);
    await cdp.send('Input.insertText', { text: secretT2PartA });
    await page.waitForTimeout(400);
    await cdp.send('Input.insertText', { text: secretT2PartB });
    await page.locator('#btn-next').tap();

    // T3: Mobile clipboard panel bulk insert (single Input.insertText, 0 keydown, 0 paste event)
    await page.locator('#task-input').tap();
    await page.waitForTimeout(420);
    await cdp.send('Input.insertText', { text: secretT3 });
    await page.locator('#btn-next').tap();

    // T4: 3 touch choices
    for (let k = 0; k < 3; k++) {
      await page.locator('label.opt').first().tap();
      await page.locator('#btn-next').tap();
    }

    await page.locator('#session-sg2-token').waitFor();
    const previewCsv = await page.locator('#harness-csv-preview').inputValue();
    const domHtml = await page.evaluate(() => document.documentElement.innerHTML);
    const [dl] = await Promise.all([page.waitForEvent('download'), page.locator('#dl-harness-csv').tap()]);
    const csvPath = path.join(tmpDir, 'harness_ios.csv');
    fs.copyFileSync(await dl.path(), csvPath);
    const csvUtf8 = fs.readFileSync(csvPath, 'utf8');

    // Guardrail 2 strict verification: ZERO typed raw text & ZERO raw UA leaked anywhere
    for (const s of [secretT1, secretT2, secretT2PartA, secretT2PartB, secretT3, secretUaTag, '비밀원문', '노출금지', 'Mozilla/5.0']) {
      assert(!csvUtf8.includes(s), `Raw secret leaked into downloaded CSV: ${s}`);
      assert(!previewCsv.includes(s), `Raw secret leaked into CSV preview: ${s}`);
      assert(!domHtml.includes(s), `Raw secret survived in completion DOM: ${s}`);
    }

    const tokMatches = csvUtf8.match(/SG2\.[0-9a-fA-F.]+/g) || [];
    assert.equal(tokMatches.length, 4, `Expected 4 SG2 tokens (session + t1..t3), got ${tokMatches.length}`);
    for (const tok of tokMatches) {
      const dec = JSON.parse(execFileSync('python', ['-B', CLI_PY, 'verify-token', tok], { encoding: 'utf8' }));
      assert.equal(dec.valid, true, `Python verify-token rejected JS SG2 token ${tok}: ${JSON.stringify(dec)}`);
    }

    // Verify Python stdlib analyzer processes Downloaded CSV cleanly
    const analyzeOut = JSON.parse(
      execFileSync('python', ['-B', ANALYZE_PY, csvPath, '--out-dir', path.join(tmpDir, 'report')], { encoding: 'utf8' })
    );
    assert.equal(analyzeOut.total_records, 1);
    assert.equal(analyzeOut.valid_token_count, 1);
    assert.equal(analyzeOut.invalid_token_count, 0);
    const st = analyzeOut.stratum_summary[0];
    assert.equal(st.platform_bucket, 'ios_webkit');
    assert.equal(st.t1_sg20_fpr_pct, 100.0);
    assert.equal(st.t1_sg21_cand_fpr_pct, 0.0);
    assert.equal(st.t2_sg20_0x800_pct, 100.0);
    assert.equal(st.t3_paste_sg21_cand_catch_pct, 100.0);
    const annCsv = fs.readFileSync(analyzeOut.outputs.annotated_csv, 'utf8').trim().split(/\r?\n/);
    const annHeaders = annCsv[0].replace(/^\uFEFF/, '').split(',');
    const annVals = annCsv[1].split(',');
    const annMap = Object.fromEntries(annHeaders.map((h, i) => [h, annVals[i]]));
    assert.equal(annMap.t2_sg21_cand_flagged, '0', 'Trusted multi-chunk speech MUST NOT trigger SG2.1 false positive');

    await ctx.close();

    // Scenario B: Untrusted synthetic JS spoof of insertDictationResult on T2 must NOT receive 0x800
    const spoofCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      isMobile: true,
      hasTouch: true,
    });
    const spoofPage = await spoofCtx.newPage();
    spoofPage.on('pageerror', (e) => errors.push(`spoof pageerror: ${e.message}`));
    spoofPage.on('request', (r) => {
      if (!r.url().startsWith('file:') && !r.url().startsWith('blob:')) requests.push(r.url());
    });
    await spoofPage.goto(HARNESS_URL);
    await spoofPage.click('#chk-consent');
    await spoofPage.click('#btn-start');

    // T1 quick text via untrusted fill
    await spoofPage.fill('#task-input', '테스트음절입력');
    await spoofPage.click('#btn-next');

    // T2 untrusted JS insertDictationResult spoof
    await spoofPage.evaluate(() => {
      const ta = document.querySelector('#task-input');
      ta.focus();
      ta.value = '위조음성입력차단테스트';
      const ev = new InputEvent('input', { bubbles: true, data: '위조음성입력차단테스트' });
      Object.defineProperty(ev, 'inputType', { value: 'insertDictationResult' });
      ta.dispatchEvent(ev);
    });
    await spoofPage.click('#btn-next');

    await spoofPage.fill('#task-input', '클립보드테스트문장입니다');
    await spoofPage.click('#btn-next');
    for (let k = 0; k < 3; k++) {
      await spoofPage.locator('label.opt').first().tap();
      await spoofPage.click('#btn-next');
    }
    await spoofPage.locator('#session-sg2-token').waitFor();
    const [dlSpoof] = await Promise.all([spoofPage.waitForEvent('download'), spoofPage.click('#dl-harness-csv')]);
    const spoofCsv = fs.readFileSync(await dlSpoof.path(), 'utf8');
    const spoofToks = spoofCsv.match(/SG2\.[0-9a-fA-F.]+/g) || [];
    assert.equal(spoofToks.length, 4);
    const t2SpoofDec = JSON.parse(execFileSync('python', ['-B', CLI_PY, 'verify-token', spoofToks[2]], { encoding: 'utf8' }));
    assert.equal(t2SpoofDec.valid, true);
    assert.equal(t2SpoofDec.flags.voice_dictation, false, 'Untrusted JS insertDictationResult spoof MUST NOT grant 0x800');
    assert.equal(t2SpoofDec.flags.ime_bypass, true);

    await spoofCtx.close();

    assert.deepEqual(errors, [], `Unexpected browser errors: ${errors}`);
    assert.deepEqual(requests, [], `Unexpected external requests: ${requests}`);
    console.log(JSON.stringify({ ok: true, zero_pii_verified: true, ios_sg21_fpr_pct: st.t1_sg21_cand_fpr_pct, spoof_0x800_blocked: true }));
  } finally {
    await browser.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
})();
