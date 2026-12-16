import {Workbook,SpreadsheetFile} from '@oai/artifact-tool'
import {readFileSync,writeFileSync} from 'node:fs'
import assert from 'node:assert/strict'
process.chdir(import.meta.dirname)
const header='id,variant,choice,check_status,consistency,started_at,finished_at,channel'
const channels= ['홈페이지','문자','현장']
const supported=[...channels,'local','practice','text','browser']
const pad=n=>String(n).padStart(2,'0')
function sample(n){
 return Array.from({length:n},(_,i)=>{
  const demo=n===100, v='BCDA'[i%4], done=demo||i%25!==0
  const t=demo?540+i:i<200?720+i%55:(i*37)%1435
  const time=m=>'2026-10-10T'+pad(Math.floor(m/60))+':'+pad(m%60)+':00+09:00'
  const fail=demo?i<7||i===52:i%13===0
  const status=v==='A'?'na':fail?'fail':!done?'missing':!demo&&i%19===0?'unsure':'pass'
  return ['SG'+String(i+1).padStart(4,'0'),v,done?((demo?i:i*31%100)<52?'A':'B'):'',status,
   (demo?i===0||i===3:i%17===0)?'conflict':done?'ok':'unknown',time(t),done?time(t+3):'',channels[i%3]]
 })
}
function parse(bytes){
 assert(bytes.subarray(0,3).equals(Buffer.from('\ufeff')),'BOM')
 const [h,...lines]=new TextDecoder('utf-8',{fatal:true}).decode(bytes).trimEnd().split(/\r?\n/)
 assert.equal(h,header)
 const ids=new Set()
 function time(s){
  assert(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+09:00$/.test(s))
  assert.equal(new Date(s.slice(0,19)+'Z').toISOString().slice(0,19),s.slice(0,19))
  return Date.parse(s)
 }
 assert(lines.length>0)
 return lines.map(line=>{
  const r=line.split(','),[id,v,c,s,k,a,b,ch]=r
  assert(r.length===8&&/^[A-Za-z0-9_][A-Za-z0-9_-]{0,63}$/.test(id)&&!ids.has(id.toUpperCase()))
  ids.add(id.toUpperCase())
  assert(/^[ABCD]$/.test(v)&&/^[AB]?$/.test(c)&&supported.includes(ch))
  assert(['pass','fail','unsure','missing','na'].includes(s)&&(v!=='A'||s==='na'))
  assert(['ok','conflict','unknown'].includes(k))
  const start=time(a)
  if(b)assert(time(b)>=start)
  return r
 })
}
const encode=rows=>Buffer.from('\ufeff'+header+'\r\n'+rows.map(r=>r.join(',')).join('\r\n')+'\r\n')
const x=sample(100)[0]
for(const bad of [encode([x,x]),encode([['',...x.slice(1)]]),encode([x]).subarray(3),Buffer.concat([encode([x]),Buffer.from([255])]),encode([x.with(6,x[5].replace('09:00:00','08:00:00'))]),encode([x.with(5,x[5].replace('10-10','02-30'))])])assert.throws(()=>parse(bad))
console.log('invalid fixtures rejected: 6')
async function build(rows,name,synthetic){
 const w=Workbook.create(), d=w.worksheets.add('점검'),s=w.worksheets.add('응답'),end=rows.length+4
 const range=(sh,a)=>sh.getRange(a)
 const paint=(r,bg,color,bold=false,size=10)=>{
  r.format.fill=bg
  r.format.font={name:'맑은 고딕',size,color,bold}
 }
 function title(sh,addr,t){
  const r=range(sh,addr);r.merge();r.values=[[t]]
  paint(r,'#20384A','#FFFFFF',true,14);r.format.rowHeight=32
 }
 for(const [sh,a] of [[d,'A1:G39'],[s,'A1:M'+end]]){
  sh.showGridLines=false
  const r=range(sh,a);r.format.columnWidth=17;r.format.rowHeight=20
  paint(r,'#F5F8FA','#172F40')
  sh.freezePanes.freezeRows(4)
 }
 title(s,'A2:M2','응답 기록  /  I열부터 자동 계산 · 완료 응답만 검토 집계')
 range(s,'F4:G'+end).format.columnWidth=34
 range(s,'A4:M4').values=[[...header.split(','),'완료','검토','복수 표시','시작 시각대','판정 가능']]
 paint(range(s,'A4:M4'),'#CEE6E5','#12464B',true)
 const raw=range(s,'A5:H'+end);raw.setNumberFormat('@');raw.values=rows
 paint(raw,'#FFFFFF','#145AB5')
 range(s,'I5:M'+end).formulas=rows.map((_,i)=>{
  const j=i+5
  return ['=--AND(C@<>"",G@<>"")','=I@*--OR(D@="fail",E@="conflict")','=I@*--AND(D@="fail",E@="conflict")','=VALUE(MID(F@,12,2))','=I@*--OR(D@="pass",D@="fail")'].map(f=>f.replaceAll('@',j))
 })
 const col=c=>'응답!'+c+'5:'+c+end
 const sum=c=>'SUM('+col(c)+')'
 const count=(c,key,m)=>'SUMIF('+col(c)+','+key+','+col(m)+')'
 const rate=(a,b)=>'=IF('+b+'=0,"—",'+a+'/'+b+')'
 function line(i,items,head=false){
  items.forEach((v,j)=>{
   const r=range(d,'ABCDEFG'[j]+i)
   if(String(v).startsWith('='))r.formulas=[[v]]
   else r.values=[[v]]
  })
  if(head)paint(range(d,'A'+i+':G'+i),'#CEE6E5','#12464B',true)
 }
 title(d,'A2:G2','해솔시 도서관 예산  /  '+(synthetic?'합성 실험':'로컬 입력')+'  ·  A 야간 개방 확대   B 전자책 확충')
 line(4,['비교 기준','A 표','B 표','완료 합계','A 비율','B 비율','선두'],true)
 for(const i of [5,6])line(i,[i===5?'전체 완료':'검토 제외 가정',...['A','B'].map((c,j)=>i===5?'='+count('C','"'+c+'"','I'):'='+'BC'[j]+'5-'+count('C','"'+c+'"','J')),'=B'+i+'+C'+i,rate('B'+i,'D'+i),rate('C'+i,'D'+i),'=IF(D@=0,"—",IF(B@=C@,"동률",IF(B@>C@,"A","B")))'.replaceAll('@',i)])
 line(7,['순위 경고','=IF(D6=0,"비교 불가",IF(G5=G6,"유지",IF(OR(G5="동률",G6="동률"),"동률 변화","순위 역전")))'])
 paint(range(d,'B7'),'#FFF0D4','#8A4204',true)
 range(d,'C7:G7').merge();range(d,'C7').values=[['검토는 민감도 분석용입니다. AI 사용을 단정하거나 자동 배제하지 마세요.']]
 line(9,['미완료','검토 합집합','복수 표시','오답','판정 가능','오답률','불일치'],true)
 line(10,['=COUNTA('+col('A')+')-D5','='+sum('J'),'='+sum('K'),'='+count('D','"fail"','I'),'='+sum('M'),rate('D10','E10'),'='+count('E','"conflict"','I')])
 line(12,['채널','노출 입력','시작','완료','시작 / 노출','완료 / 시작','노출 확인'],true)
 const labels=synthetic?channels:[...new Set(rows.map(r=>r[7]))]
 assert(labels.length<=3,'한 파일에 채널은 최대 3개입니다')
 labels.forEach((c,j)=>{
  const i=13+j
  line(i,[c,synthetic?rows.length*(j+1):'','=COUNTIF('+col('H')+',A'+i+')','='+count('H','A'+i,'I'),rate('C'+i,'B'+i),rate('D'+i,'C'+i),'=IF(B@="","미입력",IF(B@<C@,"확인","정상"))'.replaceAll('@',i)])
 })
 paint(range(d,'B13:B15'),'#FFFFFF','#145AB5')
 line(17,['시각대 (KST)','시작 수','급증 확인','시간당 평균','기준 배수','유형','오답률'],true)
 line(18,[0,'=COUNTIF('+col('L')+',A18)','=IF(B18>D18*E18,"급증","")','=AVERAGE(B18:B41)',2])
 paint(range(d,'E18'),'#FFFFFF','#145AB5')
 for(let i=19;i<=41;i++)line(i,[i-18,'=COUNTIF('+col('L')+',A'+i+')','=IF(B'+i+'>$D$18*$E$18,"급증","")'])
 for(const [j,v] of [...'ABCD'].entries()){
  const i=18+j
  range(d,'F'+i).values=[[v]]
  range(d,'G'+i).formulas=[[rate('COUNTIFS('+col('B')+',F'+i+','+col('D')+',"fail",'+col('I')+',1)',count('B','F'+i,'M'))]]
 }
 for(const a of ['E5:F6','F10','E13:F15','G18:G21'])range(d,a).setNumberFormat('0.00%')
 range(d,'D18').setNumberFormat('0.0')
 range(d,'A18:A41').setNumberFormat('00"시"')
 const file=await SpreadsheetFile.exportXlsx(w)
 await file.save(name+'.xlsx')
}
if(process.argv[2]==='--check'){
 for(const path of process.argv.slice(3)){
  const rows=parse(readFileSync(path))
  assert(new Set(rows.map(r=>r[7])).size<=3)
  console.log(path,rows.length)
 }
}else if(process.argv[2])await build(parse(readFileSync(process.argv[2])),'custom',false)
else for(const n of [100,1000]){
 const name=n===100?'reversal':'survey',path='../datasets/'+name+'.csv'
 writeFileSync(path,encode(sample(n)))
 await build(parse(readFileSync(path)),name,true)
}
