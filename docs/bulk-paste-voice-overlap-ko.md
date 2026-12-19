# K=2와 한 번에 들어오는 받아쓰기의 경계

**권고는 SG2.1-cand의 K=2와 한계 표기 유지다.** 추가 분류기 개발은 보류한다. 국내 사용률이 낮다고 확인해서 내린 결정은 아니다. 키 수를 줄이면 실측에서 확인한 삽입을 놓치고, 같은 이벤트를 내는 음성과 에이전트를 현재 자료로 가를 수 없다. 무표지 일괄 입력은 출처 미상의 검토 신호로 해석한다. 원본을 보존하고 검토 전후 A/B를 함께 본다.

## 국내 사용 비중과 투자 판단

2026-12-19 기준 과기정통부·NIA·방통위, 한국갤럽·오픈서베이·메조미디어, 업체 지원 문서와 한국어·영어 논문 검색에서 한국 모바일 설문 단답 중 키보드 마이크나 OS 받아쓰기로 쓴 비율을 표본·연도·질문 문구와 함께 확인하지 못했다. 일반 모바일 문자 입력 비중도 해당 조건에 맞는 국내 수치를 찾지 못했다. 검색어는 ‘음성 입력’, ‘받아쓰기’, ‘스마트폰 문자 입력 이용률’, ‘Korean smartphone voice typing prevalence’ 등이다. 음성 검색·비서·대화 이용률과 설정 가능 여부는 분모가 달라 대입하지 않았다. [NIA 2024 디지털정보격차 실태조사](https://www.nia.or.kr/common/board/Download.do?bcIdx=27832&cbIdx=81623&fileNo=1) PDF 329쪽의 음성 입력 및 출력은 설정 항목 예시다. PDF 추출 텍스트에서 공백을 제거하고 음성입력·받아쓰기·키보드마이크를 검색했으며 그림 속 문구는 확인 범위 밖이다. 검색 범위 밖 자료의 존재 여부는 알 수 없다.

[12/18 밤 기준 실측 집계](../detector/real30_cohort_sg21_audit.csv) 2–31행에서 Q1 자연 입력과 Q2 지정 붙여넣기의 진단용 청크 표지는 각각 0/30이다. iOS 상·하한은 같은 표본이므로 한 번만 센다. Q3 기록 9건 중 iOS 스트리밍 음성 2건에서 표지가 있다. 나머지 7건은 교정이다. Q3 미기록 21건의 음성 사용 여부와 전체 trusted 건수는 알 수 없다. CSV에 trusted 열이 없고 청크 진단은 bulk가 켜지면 꺼지므로 0/30을 음성 미사용으로 읽을 수 없다. [기존 관찰 87행](cohort-early-findings-ko.md)은 두 iOS 사례 모두 명시적 받아쓰기 표지 없이 여러 번 입력됐다고 보고한다. 이 둘은 bulk 0/2, 후보 전체 표시 2/2다. 단일 입력 음성으로 확인된 사례는 없고 과제별 기록에서 자연 사용률을 추정할 수 없다.

정상 응답 1만 건당 음성 관련 bulk 검토 기대 건수는 10,000 × 음성 응답 비중 × 음성 중 무표지·6음절 이상·단일 입력·kd≤2 조건에 해당하는 비중이다(별도 paste나 사전 집계 플래그 없음 가정). 가령 두 비중이 0.1%와 10%면 1건, 1%와 10%면 10건, 1%와 50%면 50건이다. 모두 가정값이다. K=1 대비 증가분은 마지막 조건을 kd=2로 좁힌 값이다. 합성 격자의 적중률을 여기에 곱하지 않는다. 사용률 근거가 약해 실험을 축소하지 않았다. 실제 단일 입력 음성이 확인되거나 검토 부담이 관측될 때만 별도 유보 표시를 재평가할 가치가 있다.

## 후보 비교

기준은 [판정 코드](../detector/paradata.py) 198–225행의 일괄 입력 신호다. Q2의 무표지는 paste 이벤트가 없다는 뜻이다. 마지막 두 열은 각각 별도의 합성 시나리오다.

|방안|실측 Q1 오탐|실측 Q2 포착|그중 무표지|합성 음성 오탐|합성 에이전트 포착|
|---|---:|---:|---:|---:|---:|
|현행 K=2|0/30|30/30|5/5|18/24|18/24|
|K=1|0/30|29/30|4/5|12/24|12/24|
|과거 K=0|0/30|26/30|1/5|6/24|6/24|
|K=2, 무paste 음성 추정 시 유보|0/30|25–30/30|0–5/5|9/24|9/24|
|K=2, 최소 15음절|0/30|29–30/30|4–5/5|9/24|9/24|
|명시적 paste만|0/30|25/30|0/5|0/24|0/24|

- [기존 민감도 집계](../detector/coh_r30_bulk_kd_sensitivity.csv) 2·4·6, 16·18·20, 30·32·34·36행과 실측 감사표 19–22행이 근거다. Q2는 명시적 25건과 kd 0/1/2 각 1/3/1건이다. K만 바꿔도 후보 전체 Q2는 모두 30/30이다. 다른 신호가 남기 때문이다. Q1은 기존 양성이 없어 완화해도 0이다.
- 범위는 신뢰구간이 아닌 집계로 가능한 경계다. 음성 추정은 하네스의 voice_dictation_sg2이며 실측 감사표에 이 열이 없다. 유보는 두 입력 신호만 별도 검토로 옮기는 가정이다. 15음절 기준은 하네스 청크 길이 경계다. kd 1·2의 음절당 키 수 지표 6·11은 각각 round(100 × kd / 길이)로, 길이 14 이하면 최소 7·14여야 하므로 네 건은 유지된다. kd 0 한 건은 길이를 역산할 수 없다. 사전 계산한 bulk_no_kd_fields는 독립 OR 조건이라 기존 스윕처럼 0으로 두고 재계산했다. 해당 비트를 그대로 넘기면 K나 길이 변경만으로는 해제되지 않는다.
- 0건 관측의 단측 95% Clopper–Pearson 상한은 1 − 0.05^(1/n)이다. Q1 오탐 및 현행 Q2 누락 0/30은 각각 9.50%, 무표지 누락 0/5는 45.07%, Q3 bulk 0/9는 28.31%, 그중 음성 0/2는 77.64%다. 독립 동일확률 가정의 참고치다. 자기실험과 반복 과제가 있고 합성은 고정 격자라 모집단 보장이나 합성 신뢰구간으로 해석하지 않는다.

## 로컬 Edge 합성 실험

[실행기](../mock-survey/probe_fup_synthetic.cjs) → [합성 CSV](../detector/fup_synthetic.csv) → [재계산·단위 검사](../detector/test_fup_overlap.py). 저장소 루트에서 `node mock-survey/probe_fup_synthetic.cjs` 후 `python -B detector/test_fup_overlap.py`로 재현한다. Windows Edge 159.0.4402.55, 로컬 ime-harness, Android 환경 모사다. 물리 기기·마이크 측정은 없다.

- 2–73행은 6·10·14·15·18·30음절 × 선행 Process 키 0–3회 × 세 조건이다. 포커스 후 420ms 대기했다. 무표지 음성 가정과 에이전트는 의도적으로 똑같이 CDP Input.insertText를 사용했다. 24쌍 모두 키 뒤에 trusted beforeinput 및 input이 insertText로 발생했다. CSV의 +는 trusted, -는 untrusted다. 두 입력의 관측값이 같을 때 분리 불가능함을 보인 것으로 실제 음성이 이 패턴을 내는 빈도는 측정하지 않았다.
- 6·10·14음절에서 음성 추정이 켜져 유보 시 양쪽 모두 9건씩 잃는다. K=2에서 bulk 또는 IME 신호로 넓히면 각 21/24다. K=1은 18/24, K=0은 15/24, 유보와 길이 상향은 각각 12/24다. 교정 조건은 삽입 뒤 한 글자 삭제·재입력으로 bulk 0/24지만 IME까지 보면 24/24다. 따라서 bulk 완화만으로 전체 오탐이 해결되지 않는다.
- 74–77행은 Ctrl+V·길게 누른 뒤 붙여넣기·제안 선택·정상 조합 타이핑 각 1건이다. 앞 세 가지는 DOM 이벤트 모사로 시스템 클립보드나 실제 메뉴를 쓰지 않았다. 현행 bulk는 각각 1·1·1·0이다. 제안 선택은 insertReplacementText로 가정했고 출처를 확정하지 못한다. 정상 조합은 기존 CDP 시나리오를 사용해 trace가 비어 있다. 일반적인 PC·모바일 발생률 추정에는 쓸 수 없다.

## 신호와 원문 대조

[하네스 468–539, 648–659행](../toolkit/ime-harness.html)은 paste와 beforeinput의 insertFromPaste를 세고, insertDictationResult인 trusted beforeinput만 명시적 신뢰 표지로 센다. insertFromDictation은 이 조건에 없다. insertText와 insertReplacementText는 합산한다. 조합 시작·갱신·종료, 키 종류별 수와 Backspace, 첫 포커스부터 입력까지의 시간, 청크 간격 조건을 이용할 수 있다. Ctrl 등 수식키는 제외한다. blur 횟수, 교정 여부, 직전 키 종류 범주, 지연 구간, 대체 입력 여부는 원문·키 값·절대시각 없이 추가 집계할 수 있으나 마이크 버튼 자체를 DOM에서 식별한다는 근거는 없다. 이번 합성의 이벤트 순서는 실측 수집 항목으로 추가하지 않았다.

- [Input Events 2 §8](https://www.w3.org/TR/input-events-2/)에서 insertFromPaste의 beforeinput 앞에는 paste가 온다. [UI Events 조합 이벤트](https://www.w3.org/TR/uievents/#events-compositionevents)는 음성·필기의 키 이벤트 없는 조합을 허용한다. [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Element/beforeinput_event)은 자동완성·IME 등에서 beforeinput이 없거나 취소 불가능할 수 있다고 설명한다. 이벤트 부재만으로 출처를 확정할 수 없다.
- iOS는 [Apple 안내](https://support.apple.com/ko-kr/guide/iphone/iph2c0651d2/27/ios/27)와 [WebKit 이슈 209380](https://bugs.webkit.org/show_bug.cgi?id=209380)에서 받아쓰기 및 키 입력 모사 관련 구현 논의를 확인했다. Safari 버전별 단문 이벤트 순서는 미확인이다. Android Chrome의 [Gboard](https://support.google.com/gboard/answer/2781851?hl=ko-LA)·[삼성 키보드](https://www.samsungsvc.co.kr/solution/23811) 안내는 기능 설명이다. 두 키보드별 한국어 음성·제안·길게 누르기 이벤트와 PC OS 받아쓰기의 고정 inputType은 확인하지 못했다.
- [Asher 외 OSF v3](https://osf.io/download/a3pzx_v3/) PDF 11·16쪽은 키 수가 최종 글자 수보다 적거나 붙여넣기가 있으면 수동 검토하며 자동 고침·텍스트 완성 가능성을 언급한다. [Stanford 음성 입력 실험](https://hci.stanford.edu/research/speech/paper.html)은 음성 또는 키보드로 인식 오류를 교정할 수 있게 했다. [Affonso](https://osf.io/download/enuqj/) PDF 16·37쪽은 모델 API 검증과 브라우저 에이전트 시험을 구분한다. [Malshe와 Mariappan 프리프린트](https://www.researchsquare.com/article/rs-11777113/v1.pdf) PDF 12쪽은 브라우저별 CAPTCHA 시험이다. 이 자료에서 한국어 단문 음성과 무표지 삽입을 분리하는 검증된 규칙은 확인하지 못했다.

**결정 질문** — K=2를 유지하고 무표지 일괄 입력에는 받아쓰기도 포함될 수 있다는 한계를 명시한 채, 별도 음성 유보 규칙은 보류할까요?
