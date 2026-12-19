// Synthetic only. SurveyGuard-KR LICENSE §1-B / CC BY-NC-ND 4.0.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

// Exercise both sheet layouts locally, without Apps Script or a real token.
function checkSheet() {
  const rows = [];
  const sheet = {getLastRow: () => rows.length, appendRow: row => rows.push([...row])};
  const env = {
    SpreadsheetApp: {getActiveSpreadsheet: () => ({getSheetByName: () => sheet})},
    PropertiesService: {getScriptProperties: () => ({getProperty: () => 'synthetic'})},
    Utilities: {newBlob: raw => ({getBytes: () => Buffer.from(raw)})},
    ContentService: {MimeType: {}, createTextOutput: text => ({setMimeType: () => JSON.parse(text)})}
  };
  require('node:vm').runInNewContext(fs.readFileSync(
    path.resolve(__dirname,'../toolkit/cohort-gas-backend.gs.example'),'utf8'),env);
  const payload = {schema:'human-cohort-sample/v1',token:'synthetic',answers:{}};
  for (let i=1;i<=8;i++) payload.answers['q'+i] = '가';
  const submit = () => assert.ok(env.doPost({postData:{contents:JSON.stringify(payload)}}).ok);
  submit();
  assert.deepEqual(rows[0],['received_at','source','duration_ms','touch_device','payload_json','form_version','q1b_json']);
  assert.deepEqual(rows[1].slice(4),[JSON.stringify(payload),'','']);
  payload.form_version = 'copy-r1';
  payload.metrics = {q1b:{editDistance:1}};
  submit();
  assert.deepEqual(rows[2].slice(4),[JSON.stringify(payload),'copy-r1','{"editDistance":1}']);
}

// Freeze wall time and compare serialized legacy fields, including key order.
// Never print or write the payload, even on assertion failure.
async function checkCompatibility(browser) {
  const root = path.resolve(__dirname, '..');
  const base = require('node:child_process').execFileSync('git.exe',
    ['show','e389242:toolkit/cohort.html'], {cwd:root, encoding:'utf8'});
  const current = fs.readFileSync(path.join(root,'toolkit/cohort.html'),'utf8');
  async function sample(html, extended) {
    const page = await browser.newPage();
    try {
      await page.route(/^https?:/, route => route.abort());
      await page.evaluate(() => { window.fetch = () => { throw Error('offline'); }; });
      await page.clock.setFixedTime(new Date(0));
      await page.setContent(html);
      await page.check('#consentBox');
      await page.click('#startBtn');
      await page.fill('#q1','가');
      if (extended) await page.fill('#q1b', (await page.textContent('#typingSource')) + ' ');
      await page.fill('#q2', await page.textContent('#copySource'));
      await page.fill('#q3','나');
      return await page.evaluate(extended => {
        for (let i=4;i<=8;i++) document.querySelector('[name=q'+i+']').click();
        document.querySelector('form').requestSubmit();
        const p = JSON.parse(document.querySelector('#jsonPre').textContent);
        if (extended) {
          if (p.form_version !== 'copy-r1' || p.answers.q1b !== document.querySelector('#q1b').value
              || p.metrics.q1b.editDistance !== 1 || !Number.isInteger(p.metrics.q1b.focusMs)
              || Object.prototype.hasOwnProperty.call(p.telemetry, 'q1b'))
            throw Error('extension mismatch');
          delete p.form_version;
          delete p.answers.q1b;
          delete p.metrics.q1b;
        }
        return JSON.stringify(p);
      },extended);
    } finally { await page.close(); }
  }
  const before = await sample(base,false);
  const after = await sample(current,true);
  assert.ok(before === after,'legacy payload mismatch');
  console.log('Legacy payload parity OK, including key order and fixed timestamps');
}

async function main() {
  checkSheet();
  const browser = await chromium.launch({channel:'msedge', headless:true});
  const rows = ['synthetic,case,paste,pasteChars,insertFromPaste,keydown,compStart,compUpdate,compEnd,input,editDistance'];
  try {
    await checkCompatibility(browser);
    const page = await browser.newPage();
    await page.route(/^https?:/, route => route.abort());
    await page.addInitScript(() => { window.fetch = () => { throw Error('offline'); }; });
    const cdp = await page.context().newCDPSession(page);
    for (const mode of ['paste','keys','mixed','insertText']) {
      await page.goto(pathToFileURL(path.resolve(__dirname,'../toolkit/cohort.html')).href);
      await page.reload();
      await page.check('#consentBox');
      await page.click('#startBtn');
      const text = await page.textContent('#typingSource');
      const n = mode === 'paste' ? text.length : mode === 'mixed' ? 6 : 0;
      if (n) {
        await page.evaluate(n => {
          const r = document.createRange();
          const node = document.querySelector('#typingSource').firstChild;
          r.setStart(node,0);
          r.setEnd(node,n);
          getSelection().removeAllRanges();
          getSelection().addRange(r);
        },n);
        await page.keyboard.press('Control+c');
      }
      await page.focus('#q1b');
      if (n) await page.keyboard.press('Control+v');
      if (mode === 'insertText') await cdp.send('Input.insertText',{text});
      else for (const ch of text.slice(n)) {
        if (ch === ' ') await page.keyboard.press('Space');
        else {
          const key = {key:'Process',windowsVirtualKeyCode:229};
          await cdp.send('Input.dispatchKeyEvent',{...key,type:'rawKeyDown'});
          await cdp.send('Input.imeSetComposition',{text:ch,selectionStart:1,selectionEnd:1});
          await cdp.send('Input.insertText',{text:ch});
          await cdp.send('Input.dispatchKeyEvent',{...key,type:'keyUp'});
        }
      }
      assert.equal(await page.inputValue('#q1b'),text);
      for (const id of ['q1','q2','q3']) await page.fill('#'+id,'가');
      for (let i=4;i<=8;i++) await page.locator('[name=q'+i+']').first().check();
      await page.evaluate(() => document.querySelector('form').requestSubmit());
      const m = await page.evaluate(() => {
        const p = JSON.parse(document.querySelector('#jsonPre').textContent);
        if (p.form_version !== 'copy-r1' || Object.keys(p.answers).join() !== 'q1,q2,q3,q4,q5,q6,q7,q8,_source,q1b'
          || Object.keys(p.metrics).join() !== 'q1,q2,q3,q4,q5,q6,q7,q8,q1b'
          || p.answers.q1 !== '가' || p.answers.q1b !== document.querySelector('#typingSource').textContent)
          throw Error('schema');
        const r = p.metrics.q1b;
        return [r.pasteCount,r.pasteChars,r.insertFromPasteCount,r.keydownCount,r.compositionStartCount,
          r.compositionUpdateCount,r.compositionEndCount,r.inputCount,r.editDistance];
      });
      assert.deepEqual(m.slice(0,3),[+!!n,n,+!!n]);
      assert.equal(m.at(-1),0);
      rows.push([1,mode,...m].join(','));
    }
    fs.writeFileSync(path.resolve(__dirname,'copy_r1_synthetic.csv'),rows.join('\n')+'\n');
    console.log(rows.join('\n'));
  } finally { await browser.close(); }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
