'use strict';
const {runScenario, loadPlaywright, sendKeyDownUp} = require('./probe_coh_r30_clipboard_cdp.cjs');
const fs = require('node:fs');
const path = require('node:path');

async function exercise(page, cdp, kind, length, kd) {
  const field = page.locator('#task-input');
  await field.tap();
  await field.evaluate(el => {
    window.trace = [];
    for (const name of ['keydown','paste','compositionstart','compositionend','beforeinput','input','blur']) {
      el.addEventListener(name, e => window.trace.push(name + (e.inputType ? ':' + e.inputType : '') + (e.isTrusted ? '+' : '-')));
    }
  });
  await page.waitForTimeout(420);
  for (let i=0; i<kd; i++) await sendKeyDownUp(cdp, 'Process', 229);
  const text = '가'.repeat(length);
  if (['ctrl_v','long_press','suggestion'].includes(kind)) {
    // DOM proxies only. Never touch the system clipboard.
    await field.evaluate((el, {kind,text}) => {
      if (kind === 'ctrl_v') for (const key of ['Control','v'])
        el.dispatchEvent(new KeyboardEvent('keydown',{key,ctrlKey:true,bubbles:true}));
      if (kind !== 'suggestion') el.dispatchEvent(new Event('paste',{bubbles:true}));
      const inputType = kind === 'suggestion' ? 'insertReplacementText' : 'insertFromPaste';
      for (const name of ['beforeinput','input']) {
        if (name === 'input') el.value = text;
        el.dispatchEvent(new InputEvent(name,{inputType,data:text,bubbles:true}));
      }
    }, {kind,text});
  } else {
    await cdp.send('Input.insertText',{text});
    if (kind === 'edit') {
      await field.press('Backspace');
      await cdp.send('Input.insertText',{text:'나'});
    }
  }
  return {trace:await page.evaluate(()=>window.trace.join('|'))};
}

(async()=>{
  const browser = await loadPlaywright().chromium.launch({channel:'msedge',headless:true});
  const rows=[];
  try {
    const run = async (kind,n,k) => rows.push(await runScenario(browser,{
      id:'synthetic_'+[kind,n,k].join('_'),group:kind,layoutLabel:'2벌식',
      exercise:(p,c)=>exercise(p,c,kind,n,k)
    }));
    for (const n of [6,10,14,15,18,30]) for (let k=0;k<=3;k++)
      for (const kind of ['voice_proxy','agent','edit']) await run(kind,n,k);
    for (const kind of ['ctrl_v','long_press','suggestion']) await run(kind,10,0);
    rows.push(await runScenario(browser,{id:'synthetic_typing',group:'typing',kind:'android_typing',layoutLabel:'2벌식'}));
    const keys=Object.keys(rows[0]);
    fs.writeFileSync(path.join(__dirname,'../detector/fup_synthetic.csv'),
      [keys.join(','),...rows.map(row=>keys.map(k=>row[k]).join(','))].join('\n')+'\n');
    console.log(browser.version(),rows.length);
  } finally {await browser.close();}
})();
