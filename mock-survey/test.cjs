const {chromium}=require('playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const url=require('node:url').pathToFileURL(__dirname+'/index.html').href;
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
 const page=await browser.newPage({viewport:{width:360,height:740}});
 const errors=[],requests=[],ids=new Set(),rows=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('request',r=>{if(!r.url().startsWith('file:')) requests.push(r.url())});
 await page.goto(url);
 assert.deepEqual(JSON.parse(await page.locator('#data').textContent()),require('./benchmark.json'));
 for(const [v,n,status,c,s,consistency] of [
 ['A',0,'na',0,1,'ok'],['B',1,'pass',1,0,'ok'],['C',2,'pass',0,0,'conflict'],
 ['D',1,'pass',1,2,'unknown'],['D',-1,'na',0,1,'ok'],['B',0,'fail',1,1,'conflict'],
 ['C',3,'unsure',1,0,'ok'],['D',4,'missing',0,1,'ok'],['C',1,'fail',0,1,'ok']]){
  await page.click('#'+v);
  await page.click('#next');
  assert.match(await page.locator('[role=alert]').innerText(),/선택/);
  for(let i=0;i<12;i++){
   if(i===5&&v==='D'){
    assert.equal(await page.locator('svg path').count(),3);
    if(n===-1)await page.click('#switch');
   }
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.locator('input').nth(i===5?Math.max(n,0):i===6?c:i===10?s:0).check();
   await page.click('#next');
  }
  assert.equal((await page.innerText('main')).includes('검토 표시 1건'),status==='fail'||consistency==='conflict');
  const [download]=await Promise.all([page.waitForEvent('download'),page.click('#save')]);
  const raw=fs.readFileSync(await download.path());
  assert.equal(raw.subarray(0,3).toString('hex'),'efbbbf');
  const [header,row,end]=raw.toString().slice(1).split('\r\n');
  assert.equal(header,'id,variant,choice,check_status,consistency,started_at,finished_at,channel');
  assert.equal(end,'');
  const fields=row.split(',');
  assert.deepEqual(fields.slice(1,5),[v,'AB'[c],status,consistency]);
  assert.equal(fields.length,8);assert.equal(fields[7],'local');
  for(const t of fields.slice(5,7))assert.match(t,/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+09:00$/);
  ids.add(fields[0]);rows.push(row);
  if(rows.length===6)fs.writeFileSync('sample.csv',raw);
  await page.click('#again');
 }
 await page.click('#C');
 const [partial]=await Promise.all([page.waitForEvent('download'),page.click('#partial')]);
 const incomplete=fs.readFileSync(await partial.path(),'utf8').split('\r\n')[1];
 assert.match(incomplete,/,C,,missing,unknown,[^,]+,,local$/);
 assert(!ids.has(incomplete.split(',')[0]));
 assert.equal(ids.size,9);assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
 const report={browser:browser.version(),viewport:page.viewportSize(),passed:rows.length+1,incomplete,errors,requests,rows};
 fs.writeFileSync('results.json',JSON.stringify(report,null,2)+'\n');
 console.log(report);
 }finally{await browser.close()}
})();
