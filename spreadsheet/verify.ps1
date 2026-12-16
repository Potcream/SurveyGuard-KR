$ErrorActionPreference='Stop'
$excel=New-Object -ComObject Excel.Application
$excel.DisplayAlerts=$false
try {
 foreach($name in 'reversal','survey'){
  $book=$excel.Workbooks.Open("$PSScriptRoot\$name.xlsx")
  $d=$book.Sheets.Item(1)
  $s=$book.Sheets.Item(2)
  $excel.CalculateFull()
  foreach($i in 5,6,7,10,13,14,15,18,19,20,21,30){
   "$i "+(('ABCDEFG'.ToCharArray() | ForEach-Object {$d.Range("$_$i").Text}) -join '|')
  }
  $expected=if($name -eq 'survey'){
    @{B5=490;C5=470;B6=432;C6=420;A10=40;B10=108;C10=3;D10=55;E10=685;B30=233;C30='급증';B7='유지'}
  }else{
    @{B5=52;C5=48;B6=45;C6=47;A10=0;B10=8;C10=1;D10=7;E10=75;B7='순위 역전'}
  }
  foreach($a in $expected.Keys){
    if($d.Range($a).Value2 -ne $expected[$a]){throw "$name $a mismatch"}
  }
  foreach($sheet in @($d,$s)){
    if($excel.WorksheetFunction.SumProduct($excel.Evaluate("ISERROR("+$sheet.Name+"!"+$sheet.UsedRange.Address()+")*1")) -gt 0){throw 'Excel error'}
  }
  $book.RemovePersonalInformation=$true
  $book.Save()
  $d.Range('B13').Value2=0.0
  $s.Range('G5:G1004').ClearContents() | Out-Null
  $excel.CalculateFull()
  foreach($a in 'E13','E5','F6','F10'){
   if($d.Range($a).Text -ne '—'){throw "$a zero"}
  }
  $book.Close($false)
 }
} finally {$excel.Quit()}

