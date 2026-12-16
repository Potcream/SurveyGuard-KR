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

    // 1. Google Forms CSV upload + diagnosis + downloads
    await page.setInputFiles('#csv-file', GF_CSV);
    await page.waitForFunction(() => !document.querySelector('#run-inspect').disabled);
    await page.click('#run-inspect');
    await page.locator('#sensitivity-table-wrap table').waitFor();

    const sensText = await page.locator('#sensitivity-table-wrap').innerText();
    assert(sensText.includes('전체 완료'), 'Expected sensitivity table header/row');
    const thesisText = await page.locator('#thesis-paragraph').inputValue();
    assert(thesisText.length > 40, 'Expected generated Korean thesis methodology paragraph');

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
    await soloPage.close();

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

    assert.deepEqual(errors, [], `Browser errors: ${errors}`);
    assert.deepEqual(requests, [], `Unexpected external network requests: ${requests}`);
    console.log(JSON.stringify({ ok: true, browser: browser.version(), verified_token: token, qualtrics_parsed: true, cp949_ok: true }));
  } finally {
    await browser.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
})();
