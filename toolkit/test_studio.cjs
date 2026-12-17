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
const STUDIO_URL = pathToFileURL(path.join(TOOLKIT_DIR, 'studio.html')).href;
const CLI_PY = path.join(TOOLKIT_DIR, 'surveyguard_cli.py');
const GF_CSV = path.join(TOOLKIT_DIR, 'examples', 'google_forms_sample_export.csv');
const QUALTRICS_CSV = path.join(TOOLKIT_DIR, 'examples', 'qualtrics_sample_export.csv');

(async () => {
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'sg_studio_e2e_'));

  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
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

    await page.goto(STUDIO_URL);

    // 0. Built-in 1-click sample CSV demo check (no file needed, zero external fetch)
    await page.click('#load-sample-csv');
    await page.locator('#sensitivity-table-wrap table').waitFor();
    const demoSensText = await page.locator('#sensitivity-table-wrap').innerText();
    assert(demoSensText.includes('전체 완료') && demoSensText.includes('검토 1+ 제외'), 'Expected 1-click demo sensitivity table');

    // 1. Google Forms CSV upload + diagnosis + downloads
    await page.setInputFiles('#csv-file', GF_CSV);
    await page.waitForFunction(() => !document.querySelector('#run-inspect').disabled);
    await page.click('#run-inspect');
    await page.locator('#sensitivity-table-wrap table').waitFor();

    const sensText = await page.locator('#sensitivity-table-wrap').innerText();
    assert(sensText.includes('전체 완료'), 'Expected sensitivity table header/row');
    const thesisText = await page.locator('#thesis-paragraph').inputValue();
    assert(thesisText.length > 40, 'Expected generated Korean thesis methodology paragraph');

    // Cohort short-text 3-gram homogeneity check (Copy-Type exploratory tier)
    const homogCsvPath = path.join(tmpDir, 'copytype_homog_test.csv');
    const homogRows = [
      'id,outcome,cohort,q4,q5',
      'h1,A,campus,없음,잘 모르겠음',
      'h2,A,campus,없음,잘 모르겠음',
      'h3,A,campus,없음,잘 모르겠음',
      'h4,A,campus,창가 자리 채광이 좋아서 오래 읽기 좋았음,드론 배달은 처음 듣는 얘기',
      'b1,B,panel,자료실이 조용하고 깔끔해서 좋았음,처음 들어봐서 잘 모르겠어요',
      'b2,B,panel,자료실이 조용하고 책이 많아서 좋았음,처음 들어봐서 잘 모르겠어요',
      'b3,B,panel,자료실이 조용하고 쾌적해서 좋았음,처음 들어봐서 잘 모르겠어요',
    ];
    fs.writeFileSync(homogCsvPath, '\uFEFF' + homogRows.join('\r\n') + '\r\n', 'utf8');
    await page.setInputFiles('#csv-file', homogCsvPath);
    await page.waitForFunction(() => (document.querySelector('#csv-meta').textContent || '').includes('7'));
    await page.selectOption('#sel-outcome', 'outcome');
    await page.locator('details:has(#inp-homogeneity-cols) > summary').click();
    await page.selectOption('#sel-cohort-col', 'cohort');
    await page.fill('#inp-homogeneity-cols', 'q4, q5');
    await page.click('#run-inspect');
    await page.locator('#sensitivity-table-wrap table').waitFor();
    const homogSens = await page.locator('#sensitivity-table-wrap').innerText();
    assert(homogSens.includes('[탐색] 단문 동질성 제외'), `Expected exploratory homogeneity tier column, got: ${homogSens}`);
    const homogCards = await page.locator('#signal-cards').innerText();
    assert(homogCards.includes('단문 3-gram 동질성 (탐색)') && homogCards.includes('3건'), `Expected 3 flagged Copy-Type rows (and 0 on '없음'), got: ${homogCards}`);
    // Clear exploratory input and reload Google Forms CSV for downstream checks
    await page.fill('#inp-homogeneity-cols', '');
    await page.selectOption('#sel-cohort-col', '');
    await page.setInputFiles('#csv-file', GF_CSV);
    await page.waitForFunction(() => (document.querySelector('#csv-meta').textContent || '').includes('60'));
    await page.click('#run-inspect');
    await page.locator('#sensitivity-table-wrap table').waitFor();

    const [dlCsv] = await Promise.all([page.waitForEvent('download'), page.click('#dl-annotated-csv')]);
    const csvBytes = fs.readFileSync(await dlCsv.path());
    assert.equal(csvBytes.subarray(0, 3).toString('hex'), 'efbbbf', 'Expected UTF-8 BOM on annotated CSV');
    const csvUtf8 = csvBytes.toString('utf8');
    assert(csvUtf8.includes('sg_risk_tier') && csvUtf8.includes('sg_token_status'), 'Expected sg_risk_tier and sg_token_status columns in annotated CSV');

    const [dlRep] = await Promise.all([page.waitForEvent('download'), page.click('#dl-report-html')]);
    const repHtml = fs.readFileSync(await dlRep.path(), 'utf8');
    assert(repHtml.includes('<html') && repHtml.includes('민감도'), 'Expected valid HTML report');

    // 2. CP949 Korean CSV upload check (generated via Python cp949 encoder)
    const cp949Csv = path.join(tmpDir, 'cp949_test.csv');
    execFileSync('python', [
      '-c',
      `import sys; p=sys.argv[1]; data=open(sys.argv[2],encoding='utf-8-sig').read(); open(p,'wb').write(data.encode('cp949'))`,
      cp949Csv,
      GF_CSV,
    ]);
    await page.setInputFiles('#csv-file', cp949Csv);
    await page.waitForFunction(() => {
      const m = document.querySelector('#csv-meta').textContent || '';
      return m.includes('cp949') || m.includes('euc-kr') || m.includes('60');
    });
    const cpMeta = await page.locator('#csv-meta').innerText();
    assert(!cpMeta.includes('\ufffd'), 'Expected zero replacement characters on CP949 Korean CSV');

    // 3. Qualtrics 3-row header CSV upload check
    await page.setInputFiles('#csv-file', QUALTRICS_CSV);
    await page.waitForFunction(() => (document.querySelector('#csv-meta').textContent || '').includes('Qualtrics') || (document.querySelector('#csv-meta').textContent || '').includes('60'));
    await page.click('#run-inspect');
    await page.locator('#sensitivity-table-wrap table').waitFor();

    // 4. Tab 2 Honeypot preset + standalone HTML SG2 parity + Pre-Gate Builder
    await page.click('#btn-tab-builder');
    await page.click('#load-honeypot-preset');
    const [dlStandalone] = await Promise.all([page.waitForEvent('download'), page.click('#dl-standalone-html')]);
    const standaloneHtml = fs.readFileSync(await dlStandalone.path(), 'utf8');
    assert(standaloneHtml.includes('aria-hidden') && standaloneHtml.includes('optional_tail'), 'Expected aria-hidden DOM honeypot and optional_tail in standalone HTML');

    const soloPath = path.join(tmpDir, 'standalone.html');
    fs.writeFileSync(soloPath, standaloneHtml, 'utf8');
    const soloPage = await browser.newPage({ viewport: { width: 1280, height: 840 } });
    soloPage.on('pageerror', (e) => errors.push(`solo pageerror: ${e.message}`));
    await soloPage.goto(pathToFileURL(soloPath).href);
    await soloPage.click('#btn-start');
    for (let step = 0; step < 8; step++) {
      const taCount = await soloPage.locator('#txt-ans').count();
      if (taCount > 0) {
        if (step < 7) await soloPage.fill('#txt-ans', '조용해서 공부하기 좋음');
      } else {
        await soloPage.locator('input[type="radio"]').first().check();
      }
      await soloPage.click('#btn-next');
    }
    const soloCsv = await (async () => {
      const [dlCsvSolo] = await Promise.all([soloPage.waitForEvent('download'), soloPage.click('#btn-dl')]);
      return fs.readFileSync(await dlCsvSolo.path(), 'utf8');
    })();
    const sg2Match = soloCsv.match(/SG2\.[0-9a-fA-F.]+/);
    assert(sg2Match, `Expected SG2 token in standalone CSV: ${soloCsv}`);
    const sg2Verify = JSON.parse(execFileSync('python', ['-B', CLI_PY, 'verify-token', sg2Match[0]], { encoding: 'utf8' }));
    assert.equal(sg2Verify.valid, true, `Python verify-token rejected JS SG2 token: ${JSON.stringify(sg2Verify)}`);
    assert.equal(sg2Verify.version, 'SG2');
    assert.equal(sg2Verify.flags.ime_bypass, true, 'Expected .fill() automation to trigger ime_bypass');
    await soloPage.close();

    // Verify untrusted JS spoof of insertDictationResult is rejected, while trusted delayed multi-syllable speech chunk is exempted
    const spoofPage = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
    spoofPage.on('pageerror', (e) => errors.push(`spoof pageerror: ${e.message}`));
    await spoofPage.goto(pathToFileURL(soloPath).href);
    await spoofPage.click('#btn-start');
    for (let step = 0; step < 8; step++) {
      const taCount = await spoofPage.locator('#txt-ans').count();
      if (taCount > 0) {
        if (step < 7) {
          await spoofPage.evaluate(() => {
            const ta = document.querySelector('#txt-ans');
            ta.focus();
            ta.value = '스크립트 위조 음성 입력 테스트입니다';
            const ev = new InputEvent('input', { bubbles: true, data: '스크립트 위조 음성 입력 테스트입니다' });
            Object.defineProperty(ev, 'inputType', { value: 'insertDictationResult' });
            ta.dispatchEvent(ev);
          });
        }
      } else {
        await spoofPage.locator('input[type="radio"]').first().tap();
      }
      await spoofPage.click('#btn-next');
    }
    const spoofCsv = await (async () => {
      const [dlCsvSpoof] = await Promise.all([spoofPage.waitForEvent('download'), spoofPage.click('#btn-dl')]);
      return fs.readFileSync(await dlCsvSpoof.path(), 'utf8');
    })();
    const sg2Spoof = spoofCsv.match(/SG2\.[0-9a-fA-F.]+/);
    assert(sg2Spoof, 'Expected SG2 token on spoof test');
    const sg2SpoofDec = JSON.parse(execFileSync('python', ['-B', CLI_PY, 'verify-token', sg2Spoof[0]], { encoding: 'utf8' }));
    assert.equal(sg2SpoofDec.valid, true);
    assert.equal(sg2SpoofDec.flags.voice_dictation, false, 'Untrusted JS insertDictationResult spoof must NOT get voice exemption');
    assert.equal(sg2SpoofDec.flags.ime_bypass, true);
    await spoofPage.close();

    // Verify trusted multi-syllable voice speech chunk via CDP after focus pause (>=350ms) exempts ime_bypass
    const voiceCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
    const voicePage = await voiceCtx.newPage();
    const voiceCdp = await voiceCtx.newCDPSession(voicePage);
    voicePage.on('pageerror', (e) => errors.push(`voice pageerror: ${e.message}`));
    await voicePage.goto(pathToFileURL(soloPath).href);
    await voicePage.click('#btn-start');
    for (let step = 0; step < 8; step++) {
      const taCount = await voicePage.locator('#txt-ans').count();
      if (taCount > 0) {
        if (step < 7) {
          await voicePage.locator('#txt-ans').tap();
          await voicePage.waitForTimeout(420);
          await voiceCdp.send('Input.insertText', { text: '도서관 시설이 조용해요' });
        }
      } else {
        await voicePage.locator('input[type="radio"]').first().tap();
      }
      await voicePage.click('#btn-next');
    }
    const voiceCsv = await (async () => {
      const [dlCsvVoice] = await Promise.all([voicePage.waitForEvent('download'), voicePage.click('#btn-dl')]);
      return fs.readFileSync(await dlCsvVoice.path(), 'utf8');
    })();
    const sg2Voice = voiceCsv.match(/SG2\.[0-9a-fA-F.]+/);
    assert(sg2Voice, 'Expected SG2 token on voice dictation run');
    const sg2VoiceDec = JSON.parse(execFileSync('python', ['-B', CLI_PY, 'verify-token', sg2Voice[0]], { encoding: 'utf8' }));
    assert.equal(sg2VoiceDec.valid, true);
    assert.equal(sg2VoiceDec.flags.voice_dictation, true);
    assert.equal(sg2VoiceDec.flags.ime_bypass, false, 'Trusted voice chunk must NOT trigger ime_bypass');
    assert.equal(sg2VoiceDec.flags.paste_detected, false);
    await voiceCtx.close();

    // Verify paste event flags paste_detected in SG2
    const pastePage = await browser.newPage({ viewport: { width: 1280, height: 840 } });
    pastePage.on('pageerror', (e) => errors.push(`paste pageerror: ${e.message}`));
    await pastePage.goto(pathToFileURL(soloPath).href);
    await pastePage.click('#btn-start');
    for (let step = 0; step < 8; step++) {
      const taCount = await pastePage.locator('#txt-ans').count();
      if (taCount > 0) {
        if (step < 7) {
          await pastePage.evaluate(() => {
            const ta = document.querySelector('#txt-ans');
            ta.focus();
            ta.value = '복사 붙여넣기한 도서관 의견입니다';
            const ev = new InputEvent('input', { bubbles: true, data: '복사 붙여넣기한 도서관 의견입니다' });
            Object.defineProperty(ev, 'inputType', { value: 'insertFromPaste' });
            ta.dispatchEvent(ev);
          });
        }
      } else {
        await pastePage.locator('input[type="radio"]').first().check();
      }
      await pastePage.click('#btn-next');
    }
    const pasteCsv = await (async () => {
      const [dlCsvPaste] = await Promise.all([pastePage.waitForEvent('download'), pastePage.click('#btn-dl')]);
      return fs.readFileSync(await dlCsvPaste.path(), 'utf8');
    })();
    const sg2Paste = pasteCsv.match(/SG2\.[0-9a-fA-F.]+/);
    assert(sg2Paste, 'Expected SG2 token on paste run');
    const sg2PasteDec = JSON.parse(execFileSync('python', ['-B', CLI_PY, 'verify-token', sg2Paste[0]], { encoding: 'utf8' }));
    assert.equal(sg2PasteDec.valid, true);
    assert.equal(sg2PasteDec.flags.paste_detected, true, 'Paste must trigger paste_detected');
    await pastePage.close();

    await page.click('#load-preset');
    await page.fill('#inp-prefill-url', 'https://docs.google.com/forms/d/e/EXAMPLE/viewform?usp=pp_url&entry.999999={{SG_TOKEN}}');
    const [dlGate] = await Promise.all([page.waitForEvent('download'), page.click('#dl-pregate-html')]);
    const gatePath = path.join(tmpDir, 'pre-gate.html');
    fs.copyFileSync(await dlGate.path(), gatePath);

    const gatePage = await browser.newPage({ viewport: { width: 390, height: 844 } });
    gatePage.on('pageerror', (e) => errors.push(`gate pageerror: ${e.message}`));
    gatePage.on('request', (r) => {
      if (!r.url().startsWith('file:')) requests.push(`gate request: ${r.url()}`);
    });
    await gatePage.goto(pathToFileURL(gatePath).href);
    await gatePage.click('#start-gate');
    await gatePage.locator('input[type="radio"]').first().check();
    await gatePage.click('#finish-gate');

    const token = (await gatePage.locator('#sg-token-out').innerText()).trim();
    const href = await gatePage.locator('#prefill-link-out').getAttribute('href');
    assert(token.startsWith('SG1.'), `Expected SG1 token, got ${token}`);
    assert(href && href.includes(encodeURIComponent(token)) || href.includes(token), `Expected token in prefill URL: ${href}`);

    const verifyOut = execFileSync('python', ['-B', CLI_PY, 'verify-token', token], { encoding: 'utf8' });
    const decoded = JSON.parse(verifyOut);
    assert.equal(decoded.valid, true, `Python verify-token rejected JS-generated token: ${verifyOut}`);

    // 5. Tab 3 Snippets check
    await page.click('#btn-tab-snippets');
    await page.fill('#inp-prefix', 'my_');
    const qSnippet = await page.locator('#code-qualtrics').inputValue();
    const lSnippet = await page.locator('#code-limesurvey').inputValue();
    assert(qSnippet.includes('var PREFIX = "my_"'), 'Expected live prefix substitution in Tab 3 Qualtrics snippet');
    assert(lSnippet.includes('my_token'), 'Expected live prefix substitution in Tab 3 LimeSurvey snippet');

    // 6. R3 Parity: SurveyMonkey 2-row header + NFD Hangul + SG2 token + trailing commas in Studio vs CLI
    await page.click('#btn-tab-inspect');
    const smNfdPath = path.join(tmpDir, 'r3_sm_nfd_parity.csv');
    const sg2Tok = execFileSync(
      'python',
      [
        '-B',
        CLI_PY,
        'verify-token',
        execFileSync(
          'python',
          [
            '-B',
            '-c',
            'import sys; sys.path.insert(0, sys.argv[1]); from surveyguard_cli import encode_sg2_token; print(encode_sg2_token(elapsed_ms=24000,min_screen_ms=2100,cv_screen_ms=0.25,pointer_moves=45,hangul_cnt=16,ime_comp_bp=320,hover_ms_med=180,centroid_px_ds=90))',
            TOOLKIT_DIR,
          ],
          { encoding: 'utf8' }
        ).trim(),
      ],
      { encoding: 'utf8' }
    );
    const validSg2 = JSON.parse(sg2Tok).token;
    const nfdSamples = [
      '자료실이 조용하고 좌석이 많아서 공부하기 좋았음'.normalize('NFD'),
      '자료실이 조용하고 좌석이 넓어서 공부하기 좋았음',
      ('자료실이 조용하고 좌석이 편해서 공부하기 좋았음'.normalize('NFD') + '\u200b'),
    ];
    const smLines = [
      'Respondent ID,Collector ID,Start Date,End Date,서비스 만족도,,우선순위,자유의견,집단,코드',
      '   ,   ,   ,   ,도서관 야간,전자책 서비스,Response,Open-Ended Response,,',
      `1,9,2026-12-10 14:00:00,2026-12-10 14:01:00,5점,4 · 그렇다,A · 야간 개방,없음,campus,${validSg2}`,
      `2,9,2026-12-10 14:02:00,2026-12-10 14:03:00,4점,3 · 보통,B · 전자책,${nfdSamples[0]},panel,${validSg2}`,
      `3,9,2026-12-10 14:04:00,2026-12-10 14:05:00,4점,4 · 동의함,B · 전자책,${nfdSamples[1]},panel,${validSg2}`,
      `4,9,2026-12-10 14:06:00,2026-12-10 14:07:00,5점,5 · 매우 동의함,B · 전자책,${nfdSamples[2]},panel,${validSg2}`,
      ',,,,,,,,,',
    ];
    fs.writeFileSync(smNfdPath, '\uFEFF' + smLines.join('\r\n') + '\r\n', 'utf8');
    await page.setInputFiles('#csv-file', smNfdPath);
    await page.waitForFunction(() => {
      const m = document.querySelector('#csv-meta').textContent || '';
      return m.includes('SurveyMonkey') && m.includes('4행');
    });
    await page.selectOption('#sel-outcome', '우선순위');
    await page.selectOption('#sel-likert-multi', ['서비스 만족도 — 도서관 야간', '서비스 만족도 — 전자책 서비스']);
    await page.selectOption('#sel-cohort-col', '집단');
    await page.fill('#inp-homogeneity-cols', '자유의견');
    await page.click('#run-inspect');
    await page.locator('#sensitivity-table-wrap table').waitFor();
    const smSensText = await page.locator('#sensitivity-table-wrap').innerText();
    assert(smSensText.includes('서비스 만족도 — 전자책 서비스') && smSensText.includes('4.00') && smSensText.includes('Mean'), `Expected Likert '4 · 그렇다'/'5 · 매우 동의함' table in Studio: ${smSensText}`);
    const smCards = await page.locator('#signal-cards').innerText();
    assert(smCards.includes('단문 3-gram 동질성 (탐색)') && smCards.includes('3건'), `Expected NFD 3-gram parity in Studio, got: ${smCards}`);

    const cliOutDir = path.join(tmpDir, 'r3_cli_out');
    const cliSummary = JSON.parse(
      execFileSync(
        'python',
        [
          '-B',
          CLI_PY,
          'inspect',
          smNfdPath,
          '--outcome',
          '우선순위',
          '--likert',
          '서비스 만족도 — 도서관 야간,서비스 만족도 — 전자책 서비스',
          '--cohort-col',
          '집단',
          '--homogeneity-cols',
          '자유의견',
          '--out-dir',
          cliOutDir,
        ],
        { encoding: 'utf8' }
      )
    );
    assert.equal(cliSummary.platform, 'surveymonkey');
    assert.equal(cliSummary.total_rows, 4);
    assert.equal(cliSummary.complete_rows, 4);
    const cliSensCsv = fs.readFileSync(cliSummary.outputs.sensitivity, 'utf8');
    assert(cliSensCsv.includes('서비스 만족도 — 전자책 서비스,likert') && cliSensCsv.includes('4.0000') && cliSensCsv.includes('4.5000'), `Expected Likert CLI parity on '4 · 그렇다'/'5 · 매우 동의함': ${cliSensCsv}`);
    const cliAnnCsv = fs.readFileSync(cliSummary.outputs.annotated, 'utf8').trim().split(/\r?\n/);
    const cliHdr = cliAnnCsv[0].replace(/^\uFEFF/, '').split(',');
    const expIdx = cliHdr.indexOf('sg_exploratory_flag');
    assert(expIdx >= 0, 'Expected sg_exploratory_flag column in CLI annotated CSV');
    const cliExpFlagged = cliAnnCsv.slice(1).filter((ln) => ln.split(',')[expIdx] === '1').length;
    assert.equal(cliExpFlagged, 3, 'Expected exact NFD 3-gram parity between CLI and Studio');

    assert.deepEqual(errors, [], `Browser errors: ${errors}`);
    assert.deepEqual(requests, [], `Unexpected external network requests: ${requests}`);
    console.log(JSON.stringify({ ok: true, browser: browser.version(), verified_token: token, qualtrics_parsed: true, cp949_ok: true }));
  } finally {
    await browser.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
})();
