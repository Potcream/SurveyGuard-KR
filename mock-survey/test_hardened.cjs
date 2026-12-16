const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const url = require('node:url').pathToFileURL(path.join(__dirname, 'hardened.html')).href;

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    const errors = [];
    const requests = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('request', (r) => {
      if (!r.url().startsWith('file:')) requests.push(r.url());
    });
    await page.goto(url);

    const cases = [
      // [trapId, q6Idx (-1 => switch), expectedStatus, choiceIdx, consIdx, expectedConsistency]
      ['E1', 0, 'pass', 0, 1, 'ok'],
      ['E1', 1, 'fail', 1, 0, 'ok'],
      ['E2', 1, 'pass', 1, 1, 'conflict'],
      ['E2', 2, 'fail', 0, 2, 'unknown'],
      ['E3', 1, 'pass', 0, 1, 'ok'],
      ['E3', 2, 'unsure', 1, 0, 'ok'],
      ['E4', 4, 'pass', 0, 1, 'ok'],
      ['E4', 6, 'missing', 1, 0, 'ok'],
      ['E4', -1, 'na', 0, 1, 'ok'],
    ];

    let checkedRows = 0;
    for (const [trapId, q6Idx, expStatus, cIdx, sIdx, expCons] of cases) {
      await page.click(`#${trapId}`);
      await page.click('#next');
      assert.match(await page.locator('[role=alert]').innerText(), /선택/);

      for (let i = 0; i < 12; i++) {
        if (i === 5) {
          assert.equal(await page.locator('#trap-canvas').count(), 1);
          assert.equal(await page.locator('figure svg').count(), 0);
          if (q6Idx === -1) {
            await page.click('#switch');
            assert.equal(await page.locator('#trap-canvas').count(), 0);
          }
        }
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        const pick = i === 5 ? Math.max(q6Idx, 0) : i === 6 ? cIdx : i === 10 ? sIdx : 0;
        await page.locator('input[name="response"]').nth(pick).check();
        await page.click('#next');
      }

      const [dlCommon] = await Promise.all([page.waitForEvent('download'), page.click('#save')]);
      const rawC = fs.readFileSync(await dlCommon.path());
      assert.equal(rawC.subarray(0, 3).toString('hex'), 'efbbbf');
      const linesC = rawC.toString('utf8').slice(1).trim().split('\r\n');
      assert.equal(linesC[0], 'id,variant,choice,check_status,consistency,started_at,finished_at,channel');
      const colsC = linesC[1].split(',');
      assert.deepEqual(colsC.slice(1, 5), ['D', 'AB'[cIdx], expStatus, expCons]);

      const [dlPara] = await Promise.all([page.waitForEvent('download'), page.click('#save-paradata')]);
      const rawP = fs.readFileSync(await dlPara.path());
      assert.equal(rawP.subarray(0, 3).toString('hex'), 'efbbbf');
      const linesP = rawP.toString('utf8').slice(1).trim().split('\r\n');
      assert.equal(
        linesP[0],
        'id,variant,trap_id,choice,check_status,consistency,started_at,finished_at,channel,used_switch,elapsed_ms,min_screen_ms,median_screen_ms,cv_screen_ms,trusted_clicks,zero_coord_clicks,pointer_moves,pointer_path_px,paste_count,blur_count,webdriver,ua_headless,device_mismatch'
      );
      const colsP = linesP[1].split(',');
      assert.equal(colsP.length, 23);
      assert.equal(colsP[2], trapId);
      assert.equal(colsP[9], q6Idx === -1 ? '1' : '0');
      assert.equal(colsP[20], '1'); // navigator.webdriver under Playwright

      checkedRows++;
      await page.click('#again');
    }

    assert.deepEqual(errors, []);
    assert.deepEqual(requests, []);
    console.log(JSON.stringify({ ok: true, browser: browser.version(), checkedRows }));
  } finally {
    await browser.close();
  }
})();
