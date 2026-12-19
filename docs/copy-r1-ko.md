# COPY-R1 한글 따라 치기 설계

Q1 자연 입력 직후 Q1b에서 **창밖에 핀 노란 꽃 위로 참새가 뛰었어요**를 직접 입력한다. Q2는 기존 날씨 문장을 복사하는 별도 과제이며 Q3은 음성 입력이다. Q1b에는 복사 버튼이나 붙여넣기 차단·경고가 없다. 공백만 입력한 경우를 제외하고 오타도 그대로 집계한다.

## 문장 선택

|후보|음절|받침 음절|쌍초성|쌍종성|복합모음|겹받침|공백|부호|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|창밖에 핀 노란 꽃 위로 참새가 뛰었어요|16|7|2|2|2|0|6|0|
|빨간 우산을 쓴 아이가 공원 쪽으로 뛰어요|17|8|4|0|2|0|6|0|
|넓은 뜰에 놓인 화분 위로 빗방울이 떨어졌어요|19|11|2|1|2|1|6|0|

detector/copy_typing.py의 counts는 완성형을 초성·중성·종성으로 분해한다. 쌍종성 ㄲ·ㅆ은 겹받침에서 제외한다. 복합모음은 ㅘ·ㅙ·ㅚ·ㅝ·ㅞ·ㅟ·ㅢ다. 첫 문장은 꽃·뛰, 밖·었, 위·뛰가 각 유형을 두 번씩 포함한다. 모바일에서 부담을 줄이려고 겹받침이 없고 짧은 문장을 택했다. 개인 정보 없이 구체적인 장면을 묘사해 상투적인 인사말을 피했다. 자판별 난이도와 추천 확률은 측정하지 않았다.

## 양식과 비교

- human-cohort-sample/v1 유지. telemetry는 기존 q1~q8 그대로 유지하며 answers.q1b, metrics.q1b, form_version만 덧붙인다(answers._source 뒤 answers.q1b, metrics.q8 뒤 metrics.q1b, 최상위 metrics 뒤 form_version 문자열 copy-r1). 기존 양식은 버전 공란으로 legacy 처리한다.
- Q1과 같은 hangulSyllables, totalChars, compositionStartCount, compositionUpdateCount, compositionEndCount, compositionPerSyllableBp, pasteCount, pasteChars, insertFromPasteCount, dictationCount, dictationTrustedCount, keydownCount, inputCount, focusCount, firstFocusAt, lastInputAt을 쓴다. inputType은 기존 수집기의 붙여넣기·받아쓰기 분류만 센다.
- Q1b 전용 editDistance는 NFC 정규화 후 공백 포함 레벤슈타인 거리다. answers.q1b는 오타·공백을 포함한 입력 문자열을 그대로 담는다. 기존 답변 및 기기 정보의 키·타입·순서와 값의 의미는 유지한다. 로컬 Edge에서 e389242와 같은 합성 입력을 사용하고 시각을 고정해 form_version, answers.q1b, metrics.q1b만 제거한 뒤 나머지 JSON(telemetry 포함)이 같은지 검사하고, telemetry에 q1b가 있으면 실패로 본다.
- Q1b의 focusMs는 재진입을 포함한 포커스 구간 합이다. 기존 durationMs는 유지한다. detector/paradata.py의 시간 기준에 유의해 read_copy로 버전·거리·보정 시간(durationMs − focusMs)을 얻는다. 누락·이상값은 해당 지표를 None으로 둔다. 지인 30건 감사는 기존 고정 24000ms, 스레드(공개 채널) 응답 7건 감사는 기존 경과 시간을 유지한다. 37건에는 Q1b가 없다. 같은 문항끼리 음절당 조합 지표와 첫 포커스부터 마지막 입력까지의 시간을 버전별로 비교한다. 포커스 밖에서 예문을 읽는 시간과 Q2 앞 과제의 순서 효과는 제거되지 않는다.
- SG2.0 기본, SG2.1-cand K=2 승격 보류. Q1b는 기록 전용이며 자동 배제하지 않는다.

## 합성 재현

Windows 로컬 Edge에서 node mock-survey/probe_copy_r1_synthetic.cjs 실행. 파일 전용, HTTP(S) 차단, fetch 차단, 시트는 메모리 모형이다. mock-survey/copy_r1_synthetic.csv의 synthetic=1만 사용했다.

|입력|paste|pasteChars|insertFromPaste|keydown|조합 시작/갱신/끝|input|거리|
|---|---:|---:|---:|---:|---|---:|---:|
|예문 선택 후 전체 복사·붙여넣기|1|22|1|2|0/0/0|1|0|
|키·IME 모사|0|0|0|22|16/32/16|38|0|
|앞 6자 붙여넣기 후 키·IME 모사|1|6|1|18|12/24/12|29|0|
|CDP insertText 일괄 삽입|0|0|0|0|0/0/0|1|0|

한글 한 음절마다 Process 키와 imeSetComposition을 모사하고 공백은 Space로 입력했다. 물리 자판의 타수로 해석할 수 없다. paste가 없어도 일괄 삽입이 가능하다. 모바일 추천 단어(insertReplacementText 등)는 미확인이다.

## 운영자 확인 사항 [HUMAN_DEVICE_ACTION_REQUIRED]

1. verified_cohort와 public_quarantine 각각 기존 A~E(received_at, source, duration_ms, touch_device, payload_json) 뒤 F1 form_version, G1 q1b_json을 추가한다. 기존 행은 비워 둔다. 신규 빈 탭은 예제 스크립트가 머리글을 쓴다.
2. 기존 열 배치와 F·G 빈칸을 먼저 확인한다. Apps Script 예제 변경을 반영해 재배포한 뒤 양식 파일을 교체한다. G열은 metrics.q1b의 JSON 문자열이다. 이전 양식은 F·G가 공란이다. 실제 운영 환경은 확인하거나 변경하지 않았다.

SurveyGuard-KR Academic & Non-Commercial Research License §1-B (대한민국 공공기관 직접 공무 이용 특례) · CC BY-NC-ND 4.0
