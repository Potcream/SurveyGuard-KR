# 해솔시 도서관 예산 점검표

Excel에서 survey.xlsx(1,000건) 또는 reversal.xlsx(100건)를 열고 **점검** 시트를 읽는다. 데이터와 노출 수는 모두 합성값이다. 실제 주민 선호나 검증 방식의 효과를 추론할 수 없다.

1. 응답 시트 A:H는 시작 1건당 1행이다. variant A는 무검증, B는 주의력, C는 가상보기, D는 시각자료다. choice A는 야간 개방 확대, B는 전자책 확충이다.
2. 완료는 선택과 종료 시각이 있는 행이다. 미완료도 시작과 시간대에 포함한다. 완료 중 오답률은 fail / (pass + fail)이다. unsure, missing, na(무검증 또는 대체)는 이 비율의 분모에서 빠진다.
3. 응답 시트 J열의 1은 완료 중 fail 또는 conflict, K열의 1은 둘 다 해당한다. 두 표시가 겹쳐도 한 번만 센다. 전체 완료가 기본 결과다. 6행은 검토 건을 모두 뺐다고 가정한 민감도 분석이다. 오답이나 급증만으로 AI 사용을 판단하거나 자동 배제하지 않는다.
4. 점검 B13:B15에 같은 기간 채널별 노출 횟수를 직접 입력한다. 공통 CSV에는 노출 수가 없다. E18은 급증 배수로 기본값은 2다. 전체 날짜를 합친 한국 시간대별 시작 수가 24개 구간 평균 × 배수를 초과하면 급증으로 표시한다. 날짜별 연속 급증 검사는 아니다.
5. 비율 분모가 0이거나 비어 있으면 — 로 표시한다. Excel 자동 계산을 사용하고 반복 계산은 사용하지 않는다. 스킬 검사기의 n.a. 및 반복 계산 기본값과 차이가 있다. 다른 수식 오류는 숨기지 않는다.

## 재생성

저장소 루트에서 PowerShell 7과 Node.js 24를 사용한다. `@oai/artifact-tool` 패키지가 로컬 `node_modules` 또는 `NODE_PATH`에 설치되어 있어야 한다.

~~~powershell
npm install --no-save @oai/artifact-tool   # 또는 NODE_PATH 설정
node spreadsheet/build.mjs
pwsh -File spreadsheet/verify.ps1
~~~

첫 스크립트는 두 CSV와 동명 점검표를 덮어쓴다. ID 누락·중복, BOM 누락, UTF-8 손상, 시간 역전, 잘못된 날짜 거부도 시험한다. 두 번째는 Windows 데스크톱 Excel에서 두 통합 문서를 재계산하고 검증 후 저장한다. 분모 0 시험은 저장하지 않는다.

다른 합성 입력은 아래처럼 실행한다. spreadsheet/custom.xlsx를 덮어쓰며 노출은 비워 둔다. Excel에서 전체 재계산(Ctrl+Alt+F9) 후 저장한다. 행 범위가 생성 시 고정되므로 추가나 삭제는 CSV에서 작업하고 다시 생성한다. 직접 붙여넣으면 입력 검사를 건너뛴다.

~~~powershell
node spreadsheet/build.mjs ../datasets/survey.csv
~~~

입력 경로는 spreadsheet 폴더 기준이다. UTF-8 BOM, 예시 헤더 순서, 인용부호 없는 단순 쉼표 구분만 지원한다. ID는 영문·숫자·밑줄·하이픈 1~64자로 첫 글자 하이픈 금지, 대소문자 구분 없이 고유해야 한다. consistency는 ok/conflict/unknown, variant A는 na만 허용한다. 시각은 YYYY-MM-DDTHH:mm:ss+09:00이며 종료가 비면 미완료다. 채널은 홈페이지·문자·현장·local·practice·text·browser 중 파일당 최대 세 가지다. 사용자 CSV에서는 등장 순서대로 표시한다. node spreadsheet/build.mjs --check ../mock-survey/sample.csv 로 입력만 검사할 수 있다.

## Excel 대조값

- survey 시작 1,000, 미완료 40, 오답 55/685(8.03%), 불일치 56, 복수 3, 검토 108. A/B 490/470 → 432/420. 12시 시작 233건.
- reversal 첫 응답 SG0001은 A 선택에 fail과 conflict가 겹쳐 1건으로 센다. A 7건과 B 1건을 검토하면 52/48 → 45/47(48.91% 대 51.09%)로 역전된다.
