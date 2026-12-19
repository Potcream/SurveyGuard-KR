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

    // 7. Tab 4 Record-Only OS Baseline Mode & CLI<->Studio Bidirectional Parity
    function parseCsvObjects(text) {
      const clean = text.replace(/^\uFEFF/, '');
      const rows = [];
      let row = [];
      let field = '';
      let inQ = false;
      for (let i = 0; i < clean.length; i++) {
        const ch = clean[i];
        if (inQ) {
          if (ch === '"') {
            if (clean[i + 1] === '"') { field += '"'; i++; }
            else inQ = false;
          } else field += ch;
        } else {
          if (ch === '"') inQ = true;
          else if (ch === ',') { row.push(field); field = ''; }
          else if (ch === '\r') {
            if (clean[i + 1] === '\n') i++;
            row.push(field); rows.push(row); row = []; field = '';
          } else if (ch === '\n') {
            row.push(field); rows.push(row); row = []; field = '';
          } else field += ch;
        }
      }
      if (field.length > 0 || row.length > 0) { row.push(field); rows.push(row); }
      while (rows.length > 0 && rows[rows.length - 1].length === 1 && rows[rows.length - 1][0] === '') rows.pop();
      if (rows.length < 1) return [];
      const hdr = rows[0];
      return rows.slice(1).map((r) => {
        const obj = {};
        hdr.forEach((h, idx) => { obj[h] = r[idx] !== undefined ? r[idx] : ''; });
        return obj;
      });
    }

    const PROHIBITED_RO_WORDS = [
      'sg_review_tier', 'sg_risk_tier', 'sg_signals', 'sg_signal_count', 'sg_honeypot_score',
      'high_priority_review', '합격', '탈락', 'AI 판정', '봇 판정', '자동 배제', 'flagged', 'score',
    ];
    function assertNoProhibited(text, label) {
      const lower = String(text || '').toLowerCase();
      for (const w of PROHIBITED_RO_WORDS) {
        assert(!lower.includes(w.toLowerCase()), `Prohibited verdict term '${w}' found in ${label}`);
      }
    }

    await page.click('#btn-tab-record-only');
    await page.locator('#ro-load-sample-csv').waitFor();

    // 7a. Built-in 1-click synthetic sample check
    await page.click('#ro-load-sample-csv');
    await page.locator('#ro-strata-table-wrap table').waitFor();
    const roDemoMeta = await page.locator('#ro-csv-meta').innerText();
    assert(roDemoMeta.includes('합성 예제 (실측 아님)'), `Expected explicit synthetic label in meta, got: ${roDemoMeta}`);
    const roDemoTable = await page.locator('#ro-strata-table-wrap').innerText();
    assert(roDemoTable.includes('ios_webkit') && roDemoTable.includes('기준선 부족'), 'Expected 기준선 부족 on ios_webkit n=10');
    assert(roDemoTable.includes('android_ime') && roDemoTable.includes('탐색적 참고 구간'), 'Expected 탐색적 참고 구간 on android_ime n=20');
    assert(roDemoTable.includes('desktop_ime') && roDemoTable.includes('Wilks 기준 충족'), 'Expected Wilks 기준 충족 on desktop_ime n=60');
    const roResultsText = await page.locator('#ro-results').innerText();
    assertNoProhibited(roResultsText, '#ro-results (demo)');
    const roTabText = await page.locator('#tab-record-only').innerText();
    assertNoProhibited(roTabText, '#tab-record-only (demo)');

    // 7b. Multi-stratum synthetic UTF-8 BOM CSV with decoys (user_agent, open_text) + CLI parity
    const roCsvPath = path.join(tmpDir, 'ro_parity_test.csv');
    const roHdr = [
      'id', 'finished_at', 'os_stratum', 'sg_token', 'hangul_cnt', 'comp_update', 'keydown_total',
      'ime_comp_bp', 'keydown_per_syl_bp', 'paste_count', 'voice_dictation', 'chunk_dictation_candidate',
      'used_switch', 'kbd_session', 'webdriver', 'review_col_aux', 'Q1_choice', 'Q2_likert',
      'user_agent', 'open_text',
    ];
    const roDataLines = [roHdr.join(',')];
    const decoyUa = 'Mozilla/5.0 SECRET_UA_999';
    const decoyTxt = 'SECRET_FREE_TEXT_XYZ_DO_NOT_LEAK';
    let roIdx = 0;
    function pushRoRow(osStr, tok, hCnt, cu, kdTot, imeBp, kdBp, paste, voice, chunk, sw, kbd, wd, rev, q1, q2, ts) {
      roIdx++;
      const t = ts || `2026-12-10 ${String(9 + Math.floor((roIdx - 1) / 60)).padStart(2, '0')}:${String((roIdx - 1) % 60).padStart(2, '0')}:00`;
      roDataLines.push([
        `r${roIdx}`, t, osStr, tok, hCnt, cu, kdTot, imeBp, kdBp,
        paste, voice, chunk, sw, kbd, wd, rev, q1, q2, decoyUa, decoyTxt,
      ].join(','));
    }
    const validDeskSg2 = execFileSync(
      'python',
      [
        '-B', '-c',
        'import sys; sys.path.insert(0, sys.argv[1]); from surveyguard_cli import encode_sg2_token; print(encode_sg2_token(elapsed_ms=25000,min_screen_ms=2200,cv_screen_ms=0.25,pointer_moves=42,hangul_cnt=18,ime_comp_bp=320,hover_ms_med=180,centroid_px_ds=90))',
        TOOLKIT_DIR,
      ],
      { encoding: 'utf8' }
    ).trim();
    const validTouchSg2 = execFileSync(
      'python',
      [
        '-B', '-c',
        'import sys; sys.path.insert(0, sys.argv[1]); from surveyguard_cli import encode_sg2_token; print(encode_sg2_token(elapsed_ms=24000,min_screen_ms=2100,cv_screen_ms=0.24,pointer_moves=0,hangul_cnt=16,ime_comp_bp=280,hover_ms_med=0,centroid_px_ds=78,touch_session=1))',
        TOOLKIT_DIR,
      ],
      { encoding: 'utf8' }
    ).trim();
    const validVoiceSg2 = execFileSync(
      'python',
      [
        '-B', '-c',
        'import sys; sys.path.insert(0, sys.argv[1]); from surveyguard_cli import encode_sg2_token; print(encode_sg2_token(elapsed_ms=23000,min_screen_ms=2000,cv_screen_ms=0.23,pointer_moves=0,hangul_cnt=15,ime_comp_bp=0,hover_ms_med=0,centroid_px_ds=75,touch_session=1,voice_dictation=1))',
        TOOLKIT_DIR,
      ],
      { encoding: 'utf8' }
    ).trim();

    // First 90 baseline rows: ios_webkit n=10 (<19 conformal), android_ime n=20 (marginal conformal 19..58), desktop_ime n=60 (Wilks n>=59)
    for (let i = 0; i < 10; i++) {
      const kdBp = 250 + i * 32;
      pushRoRow('ios_webkit', validTouchSg2, 15, 0, Math.round(kdBp * 15 / 100), 0, kdBp, 0, 0, 0, 0, 0, 0, 'clean', i % 3 === 0 ? 'B · 전자책' : 'A · 야간개방', '4 · 그렇다');
    }
    for (let i = 0; i < 20; i++) {
      const imeBp = 150 + i * 12;
      pushRoRow('android_ime', validTouchSg2, 16, Math.round(imeBp * 16 / 100), Math.round((imeBp + 15) * 16 / 100), imeBp, imeBp + 15, 0, 0, 0, 0, 0, 0, 'clean', i % 2 === 0 ? 'A · 야간개방' : 'B · 전자책', `${(i % 3) + 3} · 보통`);
    }
    for (let i = 0; i < 60; i++) {
      const imeBp = 270 + (i % 15) * 14;
      pushRoRow('desktop_ime', validDeskSg2, 18, Math.round(imeBp * 18 / 100), Math.round(imeBp * 18 / 100), imeBp, imeBp, 0, 0, 0, 0, 0, 0, 'clean', i % 5 === 0 ? 'C · 좌석개선' : 'A · 야간개방', `${(i % 2) + 4} · 그렇다`);
    }
    // Follow-up rows (after first 90): active typing, <Q05, orthogonal voice/chunk/a11y/paste, multi-channel overlap
    pushRoRow('ios_webkit', validTouchSg2, 15, 0, 41, 0, 275, 0, 0, 0, 0, 0, 0, 'clean', 'A · 야간개방', '4 · 그렇다', '2026-12-10 11:01:00');
    pushRoRow('ios_webkit', validVoiceSg2, 15, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 'clean', 'B · 전자책', '5 · 매우 그렇다', '2026-12-10 11:02:00');
    pushRoRow('android_ime', validTouchSg2, 16, 19, 20, 120, 125, 0, 0, 0, 0, 0, 0, 'watch_row', 'B · 전자책', '2 · 그렇지 않다', '2026-12-10 11:03:00');
    pushRoRow('android_ime', validTouchSg2, 16, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 'clean', 'A · 야간개방', '5 · 매우 그렇다', '2026-12-10 11:04:00');
    pushRoRow('desktop_ime', validDeskSg2, 18, 56, 56, 310, 310, 0, 0, 0, 0, 0, 0, 'clean', 'A · 야간개방', '5 · 매우 그렇다', '2026-12-10 11:05:00');
    pushRoRow('desktop_ime', validDeskSg2, 18, 20, 20, 110, 110, 0, 0, 0, 0, 0, 1, 'watch_row', 'B · 전자책', '1 · 전혀 그렇지 않다', '2026-12-10 11:06:00');
    pushRoRow('desktop_ime', validDeskSg2, 18, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 'na_switch_audit', 'A · 야간개방', '4 · 그렇다', '2026-12-10 11:07:00');
    pushRoRow('desktop_ime', validDeskSg2, 18, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 'watch_row', 'B · 전자책', '1 · 전혀 그렇지 않다', '2026-12-10 11:08:00');

    fs.writeFileSync(roCsvPath, '\uFEFF' + roDataLines.join('\r\n') + '\r\n', 'utf8');

    await page.setInputFiles('#ro-csv-file', roCsvPath);
    await page.waitForFunction(() => (document.querySelector('#ro-csv-meta').textContent || '').includes('98행'));

    // Prohibited raw columns must NOT appear in #ro-sel-os-col options
    const osOptions = await page.locator('#ro-sel-os-col option').allInnerTexts();
    assert(!osOptions.some((o) => /^(user_agent|raw_ua|ua|raw_text|answers_json)$/i.test(o.trim())), `Prohibited raw column offered in #ro-sel-os-col: ${osOptions}`);

    await page.fill('#ro-inp-baseline-n', '90');
    await page.fill('#ro-inp-baseline-until', '');
    await page.selectOption('#ro-sel-outcome', 'Q1_choice');
    await page.selectOption('#ro-sel-likert-multi', ['Q2_likert']);
    await page.selectOption('#ro-sel-review-col', 'review_col_aux');
    await page.click('#ro-run-report');
    await page.locator('#ro-sensitivity-table-wrap table').waitFor();

    const [dlStrata] = await Promise.all([page.waitForEvent('download'), page.click('#ro-dl-strata-csv')]);
    const strataBytes = fs.readFileSync(await dlStrata.path());
    assert.equal(strataBytes.subarray(0, 3).toString('hex'), 'efbbbf', 'Expected UTF-8 BOM on record_only_strata.csv');
    const strataCsvText = strataBytes.toString('utf8');

    const [dlRoSens] = await Promise.all([page.waitForEvent('download'), page.click('#ro-dl-sensitivity-csv')]);
    const roSensBytes = fs.readFileSync(await dlRoSens.path());
    assert.equal(roSensBytes.subarray(0, 3).toString('hex'), 'efbbbf', 'Expected UTF-8 BOM on record_only_sensitivity.csv');
    const roSensCsvText = roSensBytes.toString('utf8');

    const [dlRoMd] = await Promise.all([page.waitForEvent('download'), page.click('#ro-dl-report-md')]);
    const roMdText = fs.readFileSync(await dlRoMd.path(), 'utf8');

    for (const [label, blob] of [['strata.csv', strataCsvText], ['sensitivity.csv', roSensCsvText], ['report.md', roMdText]]) {
      assert(!blob.includes(decoyUa) && !blob.includes('SECRET_UA_999'), `Decoy user_agent leaked into ${label}`);
      assert(!blob.includes(decoyTxt) && !blob.includes('SECRET_FREE_TEXT_XYZ'), `Decoy open_text leaked into ${label}`);
      assertNoProhibited(blob, label);
    }

    const studioSnapshot = await page.evaluate(() => window.__SG_LAST_RECORD_ONLY__);
    const roDomText = await page.locator('#tab-record-only').innerText();
    assert(!roDomText.includes('SECRET_UA_999') && !roDomText.includes('SECRET_FREE_TEXT_XYZ'), 'Decoy raw text leaked into Tab 4 DOM');
    assertNoProhibited(roDomText, '#tab-record-only (uploaded)');

    // CLI parity run
    const roCliOutDir = path.join(tmpDir, 'ro_cli_out');
    const roCliJson = JSON.parse(
      execFileSync(
        'python',
        [
          '-B', CLI_PY, 'record-only', roCsvPath,
          '--baseline-n', '90',
          '--outcome', 'Q1_choice',
          '--likert', 'Q2_likert',
          '--review-col', 'review_col_aux',
          '--out-dir', roCliOutDir,
        ],
        { encoding: 'utf8' }
      )
    );
    const cliStrataRows = parseCsvObjects(fs.readFileSync(roCliJson.outputs.strata, 'utf8'));
    const studioStrataRows = parseCsvObjects(strataCsvText);
    assert.equal(studioStrataRows.length, cliStrataRows.length, 'Strata row count mismatch between CLI and Studio');
    const strataNumericCols = [
      'baseline_n_all', 'baseline_n_active_typing', 'marginal_p_min', 'clopper_pearson_u95_pct',
      'baseline_min', 'baseline_q05', 'baseline_q25', 'baseline_q50', 'baseline_q75', 'baseline_max',
      'followup_n_all', 'followup_n_active_typing', 'followup_min', 'followup_q25', 'followup_q50',
      'followup_q75', 'followup_max', 'followup_below_baseline_q05_n', 'followup_below_baseline_q05_pct',
      'followup_median_shift_bp', 'paste_or_bulk_n', 'voice_0x800_n', 'chunk_dictation_cand_n',
      'a11y_switch_or_kbd_n', 'baseline_orthogonal_n', 'followup_orthogonal_n',
    ];
    for (let i = 0; i < cliStrataRows.length; i++) {
      const cr = cliStrataRows[i];
      const sr = studioStrataRows[i];
      const snap = studioSnapshot.strata[i];
      assert.equal(sr.os_stratum, cr.os_stratum);
      assert.equal(sr.primary_metric, cr.primary_metric);
      assert.equal(sr.calibration_tier, cr.calibration_tier);
      assert.equal(sr.baseline_status, cr.baseline_status);
      assert.equal(String(sr.wilks_n59_met).toLowerCase(), String(cr.wilks_n59_met).toLowerCase());
      assert.equal(snap.os_stratum, cr.os_stratum);
      for (const col of strataNumericCols) {
        if (cr[col] === '') {
          assert.equal(sr[col], '', `Expected empty ${col} on ${cr.os_stratum}`);
        } else {
          assert(Math.abs(Number(sr[col]) - Number(cr[col])) < 1e-9, `Parity mismatch on ${cr.os_stratum}.${col}: studio=${sr[col]} vs cli=${cr[col]}`);
          assert(Math.abs(Number(snap[col]) - Number(cr[col])) < 1e-9, `Snapshot mismatch on ${cr.os_stratum}.${col}: snap=${snap[col]} vs cli=${cr[col]}`);
        }
      }
    }
    // Assert ios_webkit (<19 conformal) has empty baseline_q05 and desktop_ime (>=59) is WILKS95_CALIBRATED
    const iosRow = studioStrataRows.find((r) => r.os_stratum === 'ios_webkit');
    const deskRow = studioStrataRows.find((r) => r.os_stratum === 'desktop_ime');
    assert.equal(iosRow.baseline_q05, '', 'Expected null/empty Q05 below marginal conformal n<19');
    assert.equal(iosRow.baseline_status, '기준선 부족');
    assert.equal(deskRow.calibration_tier, 'WILKS95_CALIBRATED');

    const cliSensRows = parseCsvObjects(fs.readFileSync(roCliJson.outputs.sensitivity, 'utf8'));
    const studioSensRows = parseCsvObjects(roSensCsvText);
    assert.equal(studioSensRows.length, cliSensRows.length, 'Sensitivity row count mismatch between CLI and Studio');
    for (let i = 0; i < cliSensRows.length; i++) {
      const cs = cliSensRows[i];
      const ss = studioSensRows[i];
      for (const k of ['subset', 'n', 'excluded_n', 'outcome_col', 'outcome_type', 'top1_option', 'top1_pct', 'top2_option', 'top2_pct', 'top1_top2_margin_pp', 'delta_top1_pp', 'rank_flipped', 'mean', 'sd', 'median', 'delta_mean', 'cohens_d']) {
        assert.equal(ss[k], cs[k], `Sensitivity parity mismatch at row ${i}.${k}: studio=${ss[k]} vs cli=${cs[k]}`);
      }
      if (cs.option_shares_json) {
        assert.deepEqual(JSON.parse(ss.option_shares_json), JSON.parse(cs.option_shares_json), `option_shares_json mismatch at row ${i}`);
      }
    }

    // 7c. Baseline-until parity check in Tab 4
    await page.fill('#ro-inp-baseline-n', '');
    await page.fill('#ro-inp-baseline-until', '2026-12-10 10:30:00');
    await page.click('#ro-run-report');
    await page.locator('#ro-strata-table-wrap table').waitFor();
    const untilSnap = await page.evaluate(() => window.__SG_LAST_RECORD_ONLY__);
    const cliUntilOutDir = path.join(tmpDir, 'ro_cli_until_out');
    const cliUntilJson = JSON.parse(
      execFileSync(
        'python',
        [
          '-B', CLI_PY, 'record-only', roCsvPath,
          '--baseline-until', '2026-12-10 10:30:00',
          '--outcome', 'Q1_choice',
          '--likert', 'Q2_likert',
          '--out-dir', cliUntilOutDir,
        ],
        { encoding: 'utf8' }
      )
    );
    assert.equal(untilSnap.summary.baseline_rows, cliUntilJson.baseline_rows, 'baseline-until baseline_rows parity mismatch');
    assert.equal(untilSnap.summary.followup_rows, cliUntilJson.followup_rows, 'baseline-until followup_rows parity mismatch');

    // 7d. CP949 & Qualtrics 3-row CSV parsing in Tab 4
    const roCp949Path = path.join(tmpDir, 'ro_cp949_test.csv');
    execFileSync('python', [
      '-c',
      `import sys; p=sys.argv[1]; data=open(sys.argv[2],encoding='utf-8-sig').read(); open(p,'wb').write(data.encode('cp949'))`,
      roCp949Path,
      GF_CSV,
    ]);
    await page.setInputFiles('#ro-csv-file', roCp949Path);
    await page.waitForFunction(() => {
      const m = document.querySelector('#ro-csv-meta').textContent || '';
      return m.includes('CP949') || m.includes('EUC-KR') || m.includes('60행');
    });
    const roCpMeta = await page.locator('#ro-csv-meta').innerText();
    assert(!roCpMeta.includes('\ufffd'), 'Expected zero replacement characters on CP949 CSV in Tab 4');

    await page.setInputFiles('#ro-csv-file', QUALTRICS_CSV);
    await page.waitForFunction(() => {
      const m = document.querySelector('#ro-csv-meta').textContent || '';
      return m.includes('Qualtrics') && m.includes('60행');
    });
    await page.fill('#ro-inp-baseline-n', '');
    await page.fill('#ro-inp-baseline-until', '');
    await page.click('#ro-run-report');
    await page.locator('#ro-strata-table-wrap table').waitFor();

    // 7e. GF_CSV free-text exclusion + forced-option rejection in Tab 4
    await page.setInputFiles('#ro-csv-file', GF_CSV);
    await page.waitForFunction(() => (document.querySelector('#ro-csv-meta').textContent || '').includes('60행'));
    const gfOutcomeOpts = await page.evaluate(() =>
      Array.from(document.querySelectorAll('#ro-sel-outcome option')).map((o) => o.value)
    );
    assert(!gfOutcomeOpts.includes('Q9_자유의견'), `Free-text Q9_자유의견 must NOT be in #ro-sel-outcome: ${gfOutcomeOpts}`);
    assert(gfOutcomeOpts.includes('Q1_선호학습공간') && gfOutcomeOpts.includes('Q2_디지털지원'), 'Expected Q1_선호학습공간 and Q2_디지털지원 in #ro-sel-outcome');

    await page.evaluate(() => {
      const sel = document.querySelector('#ro-sel-outcome');
      const opt = document.createElement('option');
      opt.value = 'Q9_자유의견';
      opt.textContent = 'Q9_자유의견';
      sel.appendChild(opt);
      sel.value = 'Q9_자유의견';
    });
    await page.click('#ro-run-report');
    const rejStatus = await page.locator('#ro-status').innerText();
    assert(rejStatus.includes('자유서술') || rejStatus.includes('사용할 수 없습니다'), `Expected rejection message in #ro-status, got: ${rejStatus}`);
    const roResultsHidden = await page.evaluate(() => document.querySelector('#ro-results').style.display === 'none');
    assert(roResultsHidden, 'Expected #ro-results to remain hidden on rejected outcome');
    const roSnapNull = await page.evaluate(() => window.__SG_LAST_RECORD_ONLY__ === null);
    assert(roSnapNull, 'Expected window.__SG_LAST_RECORD_ONLY__ to be cleared on rejection');
    const roTabAfterRej = await page.locator('#tab-record-only').innerText();
    assert(!roTabAfterRej.includes('학습공간 콘센트 증설을 희망합니다.'), 'Free-text answer must never render in Tab 4');
    const roDlsDisabled = await page.evaluate(() =>
      document.querySelector('#ro-dl-strata-csv').disabled &&
      document.querySelector('#ro-dl-sensitivity-csv').disabled &&
      document.querySelector('#ro-dl-report-md').disabled
    );
    assert(roDlsDisabled, 'Expected Tab 4 download buttons to remain disabled after rejection');

    // 7f. Normalized raw UA header variants + plain-named Q9 sentence prose exclusion
    const uaProseCsvPath = path.join(tmpDir, 'ro_ua_prose_guard.csv');
    const uaProseLines = ['id,finished_at,os_stratum,User Agent,user-agent,USER_AGENT,Q1_choice,Q9'];
    for (let i = 0; i < 12; i++) {
      const prose = i % 2 === 0 ? '개선 사항은 없습니다.' : '모바일 화면 크기를 조금 키워주세요.';
      uaProseLines.push([
        `u${i + 1}`,
        `2026-12-10 10:${String(i).padStart(2, '0')}:00`,
        i % 2 === 0 ? 'desktop_ime' : 'android_ime',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0',
        'Mozilla/5.0 (Linux; Android 14) Chrome/120.0.0.0',
        'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15',
        i % 3 === 0 ? 'B · 반대' : 'A · 찬성',
        prose,
      ].join(','));
    }
    fs.writeFileSync(uaProseCsvPath, '\uFEFF' + uaProseLines.join('\r\n') + '\r\n', 'utf8');
    await page.setInputFiles('#ro-csv-file', uaProseCsvPath);
    await page.waitForFunction(() => (document.querySelector('#ro-csv-meta').textContent || '').includes('12행'));
    const guardOptCheck = await page.evaluate(() => ({
      osOpts: Array.from(document.querySelectorAll('#ro-sel-os-col option')).map((o) => o.value),
      outOpts: Array.from(document.querySelectorAll('#ro-sel-outcome option')).map((o) => o.value),
    }));
    for (const blocked of ['User Agent', 'user-agent', 'USER_AGENT', 'Q9']) {
      assert(!guardOptCheck.osOpts.includes(blocked), `Blocked column '${blocked}' appeared in #ro-sel-os-col`);
      assert(!guardOptCheck.outOpts.includes(blocked), `Blocked column '${blocked}' appeared in #ro-sel-outcome`);
    }
    assert(guardOptCheck.osOpts.includes('os_stratum'), 'Expected os_stratum in #ro-sel-os-col');
    assert(guardOptCheck.outOpts.includes('Q1_choice'), 'Expected Q1_choice in #ro-sel-outcome');

    // 7g. 32-row ROUND_HALF_UP (1/32 -> 3.13%), .xx5 Type-7 quantile, and --baseline-until unparsed fallback parity
    const parity32Path = path.join(tmpDir, 'ro_parity_32.csv');
    const p32Lines = ['id,finished_at,os_stratum,hangul_cnt,comp_update,ime_comp_bp,Q1_choice,Q2_likert'];
    // 22 baseline android_ime rows (conformal n>=19): Q05=(100.0 + 0.05*0.5)=100.025->100.03, Q25=(200.1 + 0.25*0.1)=200.125->200.13
    const baseBp32 = [
      100.0, 100.0, 100.5, 150, 180,
      200.1, 200.2, 210, 220, 230,
      240, 250, 260, 270, 280,
      290, 300, 310, 320, 330,
      340, 350,
    ];
    for (let i = 0; i < 32; i++) {
      const isBase = i < 22;
      const ts = i === 0
        ? 'not-a-timestamp'
        : (isBase
          ? `2026-12-10 10:${String(i).padStart(2, '0')}:00`
          : `2026-12-10 11:${String(i).padStart(2, '0')}:00`);
      const bp = isBase ? baseBp32[i] : 280;
      const q1 = i === 31 ? 'C · 기타' : (i < 20 ? 'A · 찬성' : 'B · 반대');
      const q2 = `${(i % 5) + 1} · 보통`;
      p32Lines.push([
        `p${i + 1}`, ts, 'android_ime', 16, 32, bp, q1, q2,
      ].join(','));
    }
    p32Lines.push('missing,2026-12-10 11:55:00,android_ime,16,32,280,,3');
    fs.writeFileSync(parity32Path, '\uFEFF' + p32Lines.join('\r\n') + '\r\n', 'utf8');
    await page.setInputFiles('#ro-csv-file', parity32Path);
    await page.waitForFunction(() => (document.querySelector('#ro-csv-meta').textContent || '').includes('33행'));
    await page.fill('#ro-inp-baseline-n', '');
    await page.fill('#ro-inp-baseline-until', '2026-12-10 10:30:00');
    await page.selectOption('#ro-sel-outcome', 'Q1_choice');
    await page.selectOption('#ro-sel-likert-multi', ['Q2_likert']);
    await page.click('#ro-run-report');
    await page.locator('#ro-sensitivity-table-wrap table').waitFor();

    const p32Snap = await page.evaluate(() => window.__SG_LAST_RECORD_ONLY__);
    assert.equal(p32Snap.summary.baseline_until_unparsed_n, 1, 'Expected baseline_until_unparsed_n === 1');
    const p32CardsText = await page.locator('#ro-summary-cards').innerText();
    assert(p32CardsText.includes('파싱 실패 1건 기준선 포함'), `Expected unparsed count notice in summary card, got: ${p32CardsText}`);

    const [dlP32Strata] = await Promise.all([page.waitForEvent('download'), page.click('#ro-dl-strata-csv')]);
    const p32StrataCsv = fs.readFileSync(await dlP32Strata.path(), 'utf8');
    const [dlP32Sens] = await Promise.all([page.waitForEvent('download'), page.click('#ro-dl-sensitivity-csv')]);
    const p32SensCsv = fs.readFileSync(await dlP32Sens.path(), 'utf8');
    const [dlP32Md] = await Promise.all([page.waitForEvent('download'), page.click('#ro-dl-report-md')]);
    const p32MdText = fs.readFileSync(await dlP32Md.path(), 'utf8');
    assert(p32MdText.includes('파싱 실패 1건 기준선 포함'), 'Expected unparsed notice in Markdown report');
    assertNoProhibited(p32MdText, 'p32 report.md');

    const p32CliOutDir = path.join(tmpDir, 'ro_cli_p32_out');
    const p32CliJson = JSON.parse(
      execFileSync(
        'python',
        [
          '-B', CLI_PY, 'record-only', parity32Path,
          '--baseline-until', '2026-12-10 10:30:00',
          '--outcome', 'Q1_choice',
          '--likert', 'Q2_likert',
          '--out-dir', p32CliOutDir,
        ],
        { encoding: 'utf8' }
      )
    );
    assert.equal(p32Snap.summary.baseline_until_unparsed_n, p32CliJson.baseline_until_unparsed_n, 'baseline_until_unparsed_n CLI parity mismatch');
    const p32CliStrata = parseCsvObjects(fs.readFileSync(p32CliJson.outputs.strata, 'utf8'));
    const p32StudioStrata = parseCsvObjects(p32StrataCsv);
    const p32CliAnd = p32CliStrata.find((r) => r.os_stratum === 'android_ime');
    const p32StuAnd = p32StudioStrata.find((r) => r.os_stratum === 'android_ime');
    for (const row of [p32CliAnd, p32StuAnd]) assert.equal(Number(row.followup_n_all), 11);
    assert.equal(Number(p32StuAnd.baseline_q05), 100.03, 'Expected ROUND_HALF_UP Q05 100.025 -> 100.03');
    assert.equal(Number(p32StuAnd.baseline_q25), 200.13, 'Expected ROUND_HALF_UP Q25 200.125 -> 200.13');
    assert.equal(Number(p32StuAnd.baseline_q05), Number(p32CliAnd.baseline_q05), 'Q05 .xx5 parity mismatch with CLI');
    assert.equal(Number(p32StuAnd.baseline_q25), Number(p32CliAnd.baseline_q25), 'Q25 .xx5 parity mismatch with CLI');

    const p32CliSens = parseCsvObjects(fs.readFileSync(p32CliJson.outputs.sensitivity, 'utf8'));
    const p32StudioSens = parseCsvObjects(p32SensCsv);
    assert.equal(p32StudioSens.length, p32CliSens.length);
    const allCatRow = p32StudioSens.find((r) => r.outcome_col === 'Q1_choice' && r.subset.includes('전체 원본'));
    assert.equal(Number(allCatRow.n), 32);
    assert.equal(Number(allCatRow.top1_top2_margin_pp), 28.13);
    assert.equal(JSON.parse(allCatRow.option_shares_json)['C · 기타'], 3.13, 'Expected 1/32 = 3.125% -> 3.13% ROUND_HALF_UP');
    for (let i = 0; i < p32CliSens.length; i++) {
      const cs = p32CliSens[i];
      const ss = p32StudioSens[i];
      for (const k of ['subset', 'n', 'excluded_n', 'outcome_col', 'outcome_type', 'top1_option', 'top1_pct', 'top2_option', 'top2_pct', 'top1_top2_margin_pp', 'delta_top1_pp', 'rank_flipped', 'mean', 'sd', 'median', 'delta_mean', 'cohens_d']) {
        assert.equal(ss[k], cs[k], `p32 sensitivity parity mismatch at ${i}.${k}: studio=${ss[k]} vs cli=${cs[k]}`);
      }
      if (cs.option_shares_json) {
        assert.deepEqual(JSON.parse(ss.option_shares_json), JSON.parse(cs.option_shares_json), `p32 option_shares_json mismatch at ${i}`);
      }
    }

    assert.deepEqual(errors, [], `Browser errors: ${errors}`);
    assert.deepEqual(requests, [], `Unexpected external network requests: ${requests}`);
    console.log(JSON.stringify({ ok: true, browser: browser.version(), verified_token: token, qualtrics_parsed: true, cp949_ok: true }));
  } finally {
    await browser.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
})();
